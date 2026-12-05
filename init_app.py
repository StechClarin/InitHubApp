#!/usr/bin/env python3
"""
InitHubApp — Industrial Application Bootstrapper (DevSecOps-Optimus Edition)
----------------------------------------------------------------------------
Génère un nouveau projet applicatif complet (Django 5 + Strawberry GraphQL + Angular 22)
à partir du socle InitHubApp vers un répertoire cible choisi par l'utilisateur
(par défaut dans le même répertoire parent qu'InitHubApp).

Garanties :
1. Le template source `InitHubApp` reste 100% intact.
2. Le nouveau projet généré NE CONTIENT NI `init_app.py` NI le dossier `bootstrap/`.
3. Le nouveau projet ne contient que les 2 modules fondamentaux :
   - Module `Administration` (Comptes Utilisateurs, Rôles & Permissions)
   - Module `Référentiel` (Établissements uniquement)
4. Génère des clés cryptographiques uniques (`SECRET_KEY`, `PAYLOAD_SHIELD_SECRET`),
   configure `.env`, crée la base PostgreSQL et synchronise `routes.enum.ts`.
"""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent
BOOTSTRAP_DIR = TEMPLATE_DIR / "bootstrap"
DEFAULT_PARENT_DIR = TEMPLATE_DIR.parent

# Apps Backend autorisées dans le nouveau projet généré
ALLOWED_BACKEND_APPS = {"core", "profilmanagement", "documents"}

# Features Frontend autorisées dans le nouveau projet généré
ALLOWED_FRONTEND_FEATURES = {"auth", "dashboard", "profilmanagement", "documents"}

# Éléments exclus lors du clonage du template vers le nouveau projet
EXCLUDED_NAMES = {
    "init_app.py",
    "bootstrap",
    ".git",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".angular",
    "node_modules",
    "dist",
    "frontend_build",
    "frontend22",
    "releases",
    "db.sqlite3",
    "db.sqlite3-journal",
}


def slugify_db_name(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug or "app"


def sanitize_folder_name(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]+', "", name.strip())
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned or "NewInitHubApp"


def resolve_target_directory(user_input: str, folder_name: str) -> Path:
    """
    Résout le chemin final où sera logé le projet généré.
    - Si vide : placé dans le même répertoire parent qu'InitHubApp (`DEFAULT_PARENT_DIR / folder_name`).
    - Si le chemin saisi existe déjà (ou ne se termine pas par `folder_name`) : crée `folder_name` dedans.
    - Si le chemin saisi se termine déjà par `folder_name` : l'utilise directement.
    """
    if not user_input.strip():
        return (DEFAULT_PARENT_DIR / folder_name).resolve()

    raw_path = Path(user_input.strip()).expanduser().resolve()
    if raw_path.name.lower() == folder_name.lower():
        return raw_path
    return raw_path / folder_name


def _ignore_copy_filter(directory: str, contents: list[str]) -> set[str]:
    ignored: set[str] = set()
    dir_path = Path(directory)

    for item in contents:
        if item in EXCLUDED_NAMES or item.endswith((".pyc", ".pyo", ".log")):
            ignored.add(item)
        # Ne pas copier les fichiers uploadés dans media/
        if dir_path == TEMPLATE_DIR / "media":
            ignored.add(item)

    return ignored


def _install_canonical(source_name: str, dest_path: Path, syntax: str = "python") -> None:
    """
    Copie un fichier canonique depuis TEMPLATE_DIR/bootstrap/ vers dest_path dans le nouveau projet.
    Valide la syntaxe Python via compile() avant écriture.
    """
    source = BOOTSTRAP_DIR / source_name
    if not source.exists():
        raise FileNotFoundError(
            f"[init_app] Fichier canonique introuvable : '{source}'. Le template est incomplet."
        )

    content = source.read_text(encoding="utf-8")
    if syntax == "python":
        compile(content, str(dest_path), "exec")

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_text(content, encoding="utf-8")
    print(f"   ✔ '{dest_path.name}' installé depuis le socle canonique.")


def _prune_modules(project_dir: Path) -> None:
    """
    Garantit que seules les applications de base (Administration & Référentiel/Établissements)
    et leurs features associées sont présentes dans le projet généré.
    """
    apps_dir = project_dir / "apps"
    removed_backend_apps: list[str] = []

    if apps_dir.exists():
        for child in apps_dir.iterdir():
            if child.is_dir() and not child.name.startswith("__") and child.name not in ALLOWED_BACKEND_APPS:
                shutil.rmtree(child)
                removed_backend_apps.append(child.name)
                print(f"   - Module Backend 'apps/{child.name}' élagué.")

    features_dir = project_dir / "frontend" / "src" / "app" / "features"
    if features_dir.exists():
        for child in features_dir.iterdir():
            if child.is_dir() and child.name not in ALLOWED_FRONTEND_FEATURES:
                shutil.rmtree(child)
                print(f"   - Feature Frontend 'features/{child.name}' élaguée.")

    # Nettoyage des fichiers obsolètes éventuels
    obsolete_files = [
        project_dir / "apps" / "profilmanagement" / "models" / "contact.py",
        project_dir / "apps" / "core" / "utils" / "school_time.py",
        project_dir / "init_app.py",
    ]
    for fpath in obsolete_files:
        if fpath.exists():
            fpath.unlink()

    if (project_dir / "bootstrap").exists():
        shutil.rmtree(project_dir / "bootstrap")

    # Nettoyage de config/settings_base.py si des apps supplémentaires y figuraient
    settings_path = project_dir / "config" / "settings_base.py"
    if settings_path.exists() and removed_backend_apps:
        lines = settings_path.read_text(encoding="utf-8").splitlines(keepends=True)
        cleaned = [
            line
            for line in lines
            if not any(f"apps.{mod}.apps." in line for mod in removed_backend_apps)
        ]
        settings_path.write_text("".join(cleaned), encoding="utf-8")


def _apply_branding(project_dir: Path, app_name: str, shield_secret: str) -> None:
    """
    Injecte le nom de la nouvelle application et sa clé de chiffrement PayloadShield
    dans le Frontend et le Backend du projet généré.
    """
    initial = app_name.strip()[0].upper() if app_name.strip() else "A"

    # 1. index.html
    index_html = project_dir / "frontend" / "src" / "index.html"
    if index_html.exists():
        content = index_html.read_text(encoding="utf-8")
        content = re.sub(r"<title>.*?</title>", f"<title>{app_name}</title>", content)
        index_html.write_text(content, encoding="utf-8")

    # 2. Sidebar, Login & MainLayout
    brand_targets = [
        project_dir / "frontend" / "src" / "app" / "layout" / "components" / "sidebar" / "sidebar.component.ts",
        project_dir / "frontend" / "src" / "app" / "features" / "auth" / "login" / "login.component.ts",
        project_dir / "frontend" / "src" / "app" / "layout" / "main-layout" / "main-layout.component.ts",
    ]
    for target in brand_targets:
        if target.exists():
            content = target.read_text(encoding="utf-8")
            content = content.replace("InitHubApp", app_name).replace("Kelassy", app_name)
            content = re.sub(
                r'(<span class="text-white font-(?:black|bold) text-xl">)\s*[A-Z]\s*(</span>)',
                rf"\g<1>{initial}\g<2>",
                content,
            )
            target.write_text(content, encoding="utf-8")

    # 3. Synchronisation de la clé unique PAYLOAD_SHIELD_SECRET dans l'intercepteur Angular
    shield_ts = project_dir / "frontend" / "src" / "app" / "core" / "interceptors" / "payload-shield.interceptor.ts"
    if shield_ts.exists():
        content = shield_ts.read_text(encoding="utf-8")
        content = re.sub(
            r"const SHIELD_SECRET = '[^']+';",
            f"const SHIELD_SECRET = '{shield_secret}';",
            content,
        )
        shield_ts.write_text(content, encoding="utf-8")


def _configure_env(project_dir: Path, app_name: str, port: int, shield_secret: str) -> tuple[str, dict[str, str]]:
    """
    Génère un fichier .env propre et sécurisé dans le nouveau projet.
    """
    env_path = project_dir / ".env"
    new_secret = secrets.token_urlsafe(50)
    db_safe_name = f"db_{slugify_db_name(app_name)}"

    db_cfg = {
        "user": "postgres",
        "password": "postgres",
        "host": "localhost",
        "port": "5432",
        "admin_pass": "Admin@2026!",
    }

    # Récupération des identifiants PG locaux depuis le .env du template s'il existe
    template_env = TEMPLATE_DIR / ".env"
    if template_env.exists():
        for line in template_env.read_text(encoding="utf-8").splitlines():
            line_s = line.strip()
            if line_s.startswith("USER="):
                db_cfg["user"] = line_s.split("=", 1)[1].strip().strip("'\"")
            elif line_s.startswith("PASSWORD="):
                db_cfg["password"] = line_s.split("=", 1)[1].strip().strip("'\"")
            elif line_s.startswith("HOST="):
                db_cfg["host"] = line_s.split("=", 1)[1].strip().strip("'\"")
            elif line_s.startswith("PORT="):
                db_cfg["port"] = line_s.split("=", 1)[1].strip().strip("'\"")
            elif line_s.startswith("ADMIN_DEFAULT_PASSWORD="):
                db_cfg["admin_pass"] = line_s.split("=", 1)[1].strip().strip("'\"")

    env_content = (
        f"DEBUG=True\n"
        f"SECRET_KEY='django-insecure-{new_secret}'\n"
        f"PAYLOAD_SHIELD_SECRET='{shield_secret}'\n"
        f"DATABASE_NAME={db_safe_name}\n"
        f"USER={db_cfg['user']}\n"
        f"PASSWORD={db_cfg['password']}\n"
        f"HOST={db_cfg['host']}\n"
        f"PORT={db_cfg['port']}\n"
        f"DATABASE_URL=postgres://{db_cfg['user']}:{db_cfg['password']}@{db_cfg['host']}:{db_cfg['port']}/{db_safe_name}\n"
        f"REDIS_URL=redis://127.0.0.1:6379/1\n"
        f"ADMIN_DEFAULT_PASSWORD='{db_cfg['admin_pass']}'\n"
        f"CORS_ALLOWED_ORIGINS=http://localhost:4200,http://127.0.0.1:4200,http://localhost:{port}\n"
        f"CSRF_TRUSTED_ORIGINS=http://localhost:4200,http://127.0.0.1:4200,http://localhost:{port}\n"
        f"ALLOWED_HOSTS=localhost,127.0.0.1,*\n"
        f"HUB_API_KEY=ethernanos-hub-secret-2026\n"
    )
    env_path.write_text(env_content, encoding="utf-8")
    return db_safe_name, db_cfg


def _create_postgres_database(db_name: str, db_cfg: dict[str, str]) -> None:
    print(f"\n🐘 Vérification / Création de la base PostgreSQL '{db_name}'...")
    try:
        import psycopg2
        from psycopg2 import sql
        from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

        conn = psycopg2.connect(
            dbname="postgres",
            user=db_cfg["user"],
            password=db_cfg["password"],
            host=db_cfg["host"],
            port=db_cfg["port"],
            connect_timeout=3,
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s", (db_name,))
            if not cursor.fetchone():
                cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
                print(f"   ✅ Base de données '{db_name}' créée avec succès.")
            else:
                print(f"   ℹ️  La base de données '{db_name}' existe déjà.")
        conn.close()
    except ImportError:
        print("   ⚠️  Module 'psycopg2' non disponible dans cet interpréteur Python (étape DB ignorée).")
    except Exception as exc:
        print(f"   ⚠️  Impossible de créer la base '{db_name}' automatiquement : {exc}")


def _find_python_executable(project_dir: Path) -> str:
    candidates = [
        project_dir / ".venv" / "bin" / "python3",
        project_dir.parent / ".venv" / "bin" / "python3",
        TEMPLATE_DIR / ".venv" / "bin" / "python3",
        TEMPLATE_DIR.parent / ".venv" / "bin" / "python3",
        Path(sys.executable),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return sys.executable


def main() -> None:
    parser = argparse.ArgumentParser(description="Générateur de nouveau projet InitHubApp")
    parser.add_argument("--name", help="Nom de la nouvelle application")
    parser.add_argument("--dest", help="Chemin où loger le projet généré (défaut: parent d'InitHubApp)")
    parser.add_argument("--port", type=int, help="Port d'écoute du backend (défaut: 8000)")
    parser.add_argument("--no-db", action="store_true", help="Ne pas tenter de créer la base PostgreSQL")
    args = parser.parse_args()

    print("=" * 68)
    print("🚀 GÉNÉRATEUR DE NOUVEAU PROJET APPLICATIF — INITHUBAPP OPTIMUS")
    print("=" * 68)

    # 1. Nom de l'application
    if args.name:
        app_name = args.name.strip()
    else:
        app_name = input("\n📝 Entrez le NOM de votre application (ex: Pme Manager) : ").strip()

    if not app_name:
        print("❌ Le nom de l'application est obligatoire.")
        sys.exit(1)

    folder_name = sanitize_folder_name(app_name)

    # 2. Chemin de destination (par défaut : même répertoire parent qu'InitHubApp)
    if args.dest is not None:
        dest_input = args.dest
    else:
        dest_input = input(
            f"📂 Entrez le CHEMIN où sera logé le projet [{DEFAULT_PARENT_DIR}] : "
        ).strip()

    target_dir = resolve_target_directory(dest_input, folder_name)

    if target_dir == TEMPLATE_DIR or TEMPLATE_DIR in target_dir.parents:
        print(f"❌ Le dossier cible ({target_dir}) ne peut pas être à l'intérieur du template InitHubApp.")
        sys.exit(1)

    if target_dir.exists() and any(target_dir.iterdir()):
        print(f"❌ Le dossier cible '{target_dir}' existe déjà et n'est pas vide.")
        sys.exit(1)

    # 3. Port d'écoute
    if args.port:
        port = args.port
    else:
        port_input = input("🔌 Entrez le PORT d'écoute de l'application [8000] : ").strip()
        port = int(port_input) if port_input.isdigit() else 8000

    # 4. Clonage propre du socle vers target_dir (sans init_app.py ni bootstrap/)
    print(f"\n📦 Création du nouveau projet dans : {target_dir}")
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(TEMPLATE_DIR, target_dir, ignore=_ignore_copy_filter, dirs_exist_ok=True)
    (target_dir / "media").mkdir(parents=True, exist_ok=True)

    # Double vérification de sécurité : init_app.py ne doit JAMAIS exister dans le projet généré
    generated_init_script = target_dir / "init_app.py"
    if generated_init_script.exists():
        generated_init_script.unlink()

    # 5. Installation des fichiers canoniques (Administration + Référentiel/Établissements uniquement)
    print("\n🧱 Configuration des modules fondamentaux (Administration & Référentiel [Établissements])...")
    _prune_modules(target_dir)

    seeds_dir = target_dir / "apps" / "core" / "management" / "commands"
    _install_canonical("seed_navigation.py", seeds_dir / "seed_navigation.py", syntax="python")
    _install_canonical("seed_access.py", seeds_dir / "seed_access.py", syntax="python")
    _install_canonical("seed_roles.py", seeds_dir / "seed_roles.py", syntax="python")
    _install_canonical("seed_data.py", seeds_dir / "seed_data.py", syntax="python")
    _install_canonical(
        "component.registry.ts",
        target_dir / "frontend" / "src" / "app" / "core" / "routing" / "component.registry.ts",
        syntax="text",
    )
    _install_canonical(
        "app.routes.ts",
        target_dir / "frontend" / "src" / "app" / "app.routes.ts",
        syntax="text",
    )

    # 6. Mise à jour de ethernanos.json (Manifeste Universel v2) dans le projet généré
    manifest_path = target_dir / "ethernanos.json"
    app_uuid = str(uuid.uuid4())
    manifest = {
        "id": app_uuid,
        "name": app_name,
        "port": port,
        "version": "1.0.0",
        "exec_command": "./snake start",
        "setup_command": "./snake ether_setup",
        "url_prefix_template": "/{app_id}/{tenant_id}/",
        "ready_signal": "[HUB_SIGNAL:READY]",
        "healthcheck_path": "/api/core/health/",
        "framework": "django-angular",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n✅ Manifeste 'ethernanos.json' généré (ID: {app_uuid}, Port: {port}).")

    # 7. Branding & Clé PayloadShield unique
    shield_secret = f"shield-{secrets.token_urlsafe(24)}"
    _apply_branding(target_dir, app_name, shield_secret)
    print(f"✅ Identité visuelle '{app_name}' et bouclier réseau injectés.")

    # 8. Configuration du .env & Base PostgreSQL
    db_name, db_cfg = _configure_env(target_dir, app_name, port, shield_secret)
    print(f"✅ Fichier '.env' généré (Base: {db_name}).")

    if not args.no_db:
        _create_postgres_database(db_name, db_cfg)

    # 9. Génération des routes TypeScript (routes.enum.ts) dans le nouveau projet
    print("\n🔄 Synchronisation des routes TypeScript ('routes.enum.ts')...")
    python_exec = _find_python_executable(target_dir)
    try:
        subprocess.run(
            [python_exec, "manage.py", "start_generate_routes"],
            cwd=str(target_dir),
            check=True,
        )
        print("   ✅ 'routes.enum.ts' généré avec succès (Administration & Référentiel/Établissements).")
    except Exception as exc:
        print(f"   ⚠️  Génération différée de 'routes.enum.ts' : {exc}")

    print("\n" + "=" * 68)
    print(f"🎉 PROJET '{app_name}' GÉNÉRÉ AVEC SUCCÈS !")
    print("=" * 68)
    print(f"📍 Emplacement : {target_dir}")
    print("📋 Prochaines étapes :")
    print(f"   1. cd {target_dir}")
    print("   2. ./snake craft automigrate && ./snake seed_navigation && ./snake seed_access && ./snake seed_roles")
    print("   3. cd frontend && npm install && npm start")
    print("=" * 68 + "\n")


if __name__ == "__main__":
    main()
