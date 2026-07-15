import json
from typing import Optional


def analyze_repo(contents: list[dict], file_texts: dict[str, str]) -> dict:
    """
    Analyze repo contents and file texts to detect tech stack.
    Uses endswith() checks so nested files like server/package.json are caught.
    """
    paths = [item["path"] for item in contents]
    names = [item["name"] for item in contents]

    # ── Manifest detection ────────────────────────────────────────────────────
    MANIFEST_PATTERNS = [
        "package.json",
        "yarn.lock",
        "package-lock.json",
        "pnpm-lock.yaml",
        "requirements.txt",
        "pyproject.toml",
        "go.mod",
        "Cargo.toml",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts"
    ]

    manifests: list[str] = []
    for pattern in MANIFEST_PATTERNS:
        for p in paths:
            if p.endswith(pattern) and pattern not in manifests:
                manifests.append(pattern)
                break

    # ── Package manager ───────────────────────────────────────────────────────
    has_yarn_lock    = any(p.endswith("yarn.lock") for p in paths)
    has_pnpm_lock    = any(p.endswith("pnpm-lock.yaml") for p in paths)
    has_npm_lock     = any(p.endswith("package-lock.json") for p in paths)
    has_package_json = any(p.endswith("package.json") for p in paths)
    has_pom          = any(p.endswith("pom.xml") for p in paths)
    has_gradle       = any(p.endswith("build.gradle") or p.endswith("build.gradle.kts") for p in paths)

    if has_yarn_lock:
        package_manager = "yarn"
    elif has_pnpm_lock:
        package_manager = "pnpm"
    elif has_npm_lock or has_package_json:
        package_manager = "npm"
    elif has_pom:
        package_manager = "maven"
    elif has_gradle:
        package_manager = "gradle"
    else:
        package_manager = None

    # ── Language / framework detection ────────────────────────────────────────
    languages: list[str] = []
    frameworks: list[str] = []

    # Java
    if has_pom or has_gradle:
        if "Java" not in languages:
            languages.append("Java")
        
        for key, text in file_texts.items():
            if key.endswith("pom.xml") or key.endswith("build.gradle") or key.endswith("build.gradle.kts"):
                lower = text.lower()
                if "spring-boot" in lower and "Spring Boot" not in frameworks:
                    frameworks.append("Spring Boot")
                if "thymeleaf" in lower and "Thymeleaf" not in frameworks:
                    frameworks.append("Thymeleaf")
                if "hibernate" in lower and "Hibernate" not in frameworks:
                    frameworks.append("Hibernate")

    # Python
    has_requirements = any(p.endswith("requirements.txt") for p in paths)
    has_pyproject    = any(p.endswith("pyproject.toml") for p in paths)
    if has_requirements or has_pyproject:
        if "Python" not in languages:
            languages.append("Python")
        # Check for Python frameworks in requirements.txt
        for key, text in file_texts.items():
            if key.endswith("requirements.txt") or key.endswith("pyproject.toml"):
                lower = text.lower()
                if "fastapi" in lower and "FastAPI" not in frameworks:
                    frameworks.append("FastAPI")
                if "django" in lower and "Django" not in frameworks:
                    frameworks.append("Django")
                if "flask" in lower and "Flask" not in frameworks:
                    frameworks.append("Flask")

    # Go
    if any(p.endswith("go.mod") for p in paths):
        if "Go" not in languages:
            languages.append("Go")

    # Rust
    if any(p.endswith("Cargo.toml") for p in paths):
        if "Rust" not in languages:
            languages.append("Rust")

    # JavaScript / TypeScript — parse ALL package.json files
    for key, text in file_texts.items():
        if not key.endswith("package.json"):
            continue
        try:
            pkg = json.loads(text)
        except (json.JSONDecodeError, ValueError):
            continue

        all_deps: dict = {}
        all_deps.update(pkg.get("dependencies", {}))
        all_deps.update(pkg.get("devDependencies", {}))

        if all_deps:
            if "JavaScript" not in languages:
                languages.append("JavaScript")

        # Check for TypeScript
        if "typescript" in all_deps and "TypeScript" not in languages:
            languages.append("TypeScript")

        # Frameworks / libraries
        fw_map = {
            "react":      "React",
            "next":       "Next.js",
            "express":    "Express",
            "socket.io":  "Socket.io",
            "mongoose":   "MongoDB",
            "mongodb":    "MongoDB",
            "vue":        "Vue.js",
            "nuxt":       "Nuxt.js",
            "svelte":     "Svelte",
            "angular":    "Angular",
            "fastify":    "Fastify",
            "nestjs":     "NestJS",
            "@nestjs/core": "NestJS",
            "graphql":    "GraphQL",
            "prisma":     "Prisma",
            "tailwindcss": "Tailwind CSS",
            "vite":       "Vite",
            "webpack":    "Webpack",
            "redux":      "Redux",
            "@reduxjs/toolkit": "Redux Toolkit",
        }
        for dep_key, fw_name in fw_map.items():
            if dep_key in all_deps and fw_name not in frameworks:
                frameworks.append(fw_name)

    # Basic language fallbacks
    if any(p.endswith(".html") for p in paths) and "HTML" not in languages:
        languages.append("HTML")
    if any(p.endswith(".php") for p in paths) and "PHP" not in languages:
        languages.append("PHP")
    if any(p.endswith(".rb") for p in paths) and "Ruby" not in languages:
        languages.append("Ruby")
    if any(p.endswith(".cs") for p in paths) and "C#" not in languages:
        languages.append("C#")

    # ── Run locally steps ─────────────────────────────────────────────────────
    has_env_example = any(
        p.endswith(".env.example") or n == ".env.example"
        for p, n in zip(paths, names)
    )

    run_locally: list[str] = []

    # Step 1: clone
    run_locally.append("git clone <repo-url> && cd <repo-folder>")

    # Step 2: copy .env if example exists
    if has_env_example:
        run_locally.append("cp .env.example .env  # Fill in your environment variables")

    # Step 3: install and run
    if has_package_json:
        install_cmd = f"{package_manager} install" if package_manager else "npm install"
        run_locally.append(install_cmd)
        
        dev_cmd = None
        for key, text in file_texts.items():
            if not key.endswith("package.json"):
                continue
            try:
                pkg = json.loads(text)
                scripts = pkg.get("scripts", {})
                if "dev" in scripts:
                    dev_cmd = f"{package_manager} run dev" if package_manager else "npm run dev"
                    break
                elif "start" in scripts:
                    dev_cmd = f"{package_manager} start" if package_manager else "npm start"
                    break
            except (json.JSONDecodeError, ValueError):
                continue
        if dev_cmd:
            run_locally.append(dev_cmd)

    elif has_requirements or has_pyproject:
        run_locally.append("pip install -r requirements.txt")
        run_locally.append("uvicorn main:app --reload  # or python main.py")

    elif has_pom:
        run_locally.append("mvn clean install")
        run_locally.append("mvn spring-boot:run")
        
    elif has_gradle:
        run_locally.append("./gradlew build")
        run_locally.append("./gradlew bootRun")

    # ── Notes ─────────────────────────────────────────────────────────────────
    notes: list[str] = []
    if not has_package_json and not has_requirements and not has_pom and not has_gradle and not any(p.endswith("go.mod") for p in paths):
        notes.append("No recognized dependency manifest found. Tech stack detection may be incomplete.")
    if len(contents) >= 200:
        notes.append("Repo crawl limit (200 items) reached. Some files may not be analyzed.")

    return {
        "languages": languages,
        "frameworks": frameworks,
        "manifests": manifests,
        "package_manager": package_manager,
        "folder_structure": paths,
        "run_locally": run_locally,
        "notes": notes,
    }
