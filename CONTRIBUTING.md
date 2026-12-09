# Contributing to Inbound Call Agent

1. Create a branch from `main`:
   ```bash
   git checkout main
   git pull origin main
   git checkout -b feat/your-change
   ```
2. Keep `.env` and Google Cloud credentials out of git.
3. Run tests before opening a Pull Request:
   ```bash
   cd marco_project
   python3 manage.py test core
   ```
4. Open a Pull Request against `main`.
