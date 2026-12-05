from django.db.models.signals import post_save, post_delete, m2m_changed
from django.dispatch import receiver
from django.core.cache import cache
from django.forms.models import model_to_dict
from apps.core.models.user_audit_model import UserAuditModel
from apps.core.models.sync_log import SyncLog
import json
import uuid
import os
import threading
from contextlib import contextmanager

CACHE_SENSITIVE_MODELS = {
    'establishment',
    'establishmentmembership',
    'role',
    'permission',
    'tenantlicense',
    'module',
    'page',
    'user',
}


def _invalidate_security_cache_if_needed(sender):
    model_name = getattr(getattr(sender, '_meta', None), 'model_name', '')
    if model_name in CACHE_SENSITIVE_MODELS:
        try:
            cache.clear()
        except Exception:
            pass

_local = threading.local()

@contextmanager
def skip_sync_tracking():
    old = getattr(_local, 'disabled', False)
    _local.disabled = True
    try:
        yield
    finally:
        _local.disabled = old

def disable_sync_tracking():
    _local.disabled = True

def enable_sync_tracking():
    _local.disabled = False

def is_sync_tracking_disabled():
    if os.environ.get('SKIP_SYNC_TRACKING') == '1':
        return True
    return getattr(_local, 'disabled', False)

def custom_serializer(obj):
    if isinstance(obj, uuid.UUID):
        return str(obj)
    try:
        if hasattr(obj, 'url'):
            return obj.url
    except ValueError:
        return None
    return str(obj)

@receiver(post_save)
def track_sync_save(sender, instance, created, **kwargs):
    _invalidate_security_cache_if_needed(sender)
    if is_sync_tracking_disabled():
        return

    # On ignore le SyncLog lui-même et les modèles sans PK UUID
    if isinstance(instance, SyncLog):
        return
        
    # La base de notre synchro est l'ID UUID (Global Unique)
    if not isinstance(instance.pk, uuid.UUID):
        return

    action = 'CREATE' if created else 'UPDATE'
    
    try:
        # Conversion du modèle en dict pour le JSON
        full_dict = model_to_dict(instance)
        
        # Le model_to_dict ne prend pas les UUID fields correctement parfois, on s'assure de l'ID
        payload_json = json.dumps(full_dict, default=custom_serializer)
        
        SyncLog.objects.create(
            model_name=sender._meta.model_name,
            object_uuid=instance.pk,
            action=action,
            payload=json.loads(payload_json)
        )
    except Exception as e:
        # En prod, on loggerait l'erreur sans bloquer le save principal
        print(f"Error tracking sync for {sender.__name__}: {e}")

@receiver(post_delete)
def track_sync_delete(sender, instance, **kwargs):
    _invalidate_security_cache_if_needed(sender)
    if is_sync_tracking_disabled():
        return

    if isinstance(instance, SyncLog) or not isinstance(instance.pk, uuid.UUID):
        return

    try:
        SyncLog.objects.create(
            model_name=sender._meta.model_name,
            object_uuid=instance.pk,
            action='DELETE',
            payload=None
        )
    except Exception as e:
        print(f"Error tracking delete for {sender.__name__}: {e}")


@receiver(m2m_changed)
def track_m2m_security_change(sender, instance, action, **kwargs):
    if action in ('post_add', 'post_remove', 'post_clear'):
        _invalidate_security_cache_if_needed(instance.__class__)
