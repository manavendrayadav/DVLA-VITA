# Contributing to VITA

First off, thank you for considering contributing to VITA (Vulnerable Intelligent Travel Agent)! It's people like you that make the open-source community such an amazing place to learn, inspire, and create.

## How to Contribute

### 1. Set up your local environment

1. Fork the repository on GitHub.
2. Clone your fork locally:
   ```bash
   git clone https://github.com/YOUR_USERNAME/DVLA-VITE.git
   cd DVLA-VITE
   ```
3. Create a virtual environment and install dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   pip install -r requirements-dev.txt
   ```
4. Copy `.env.example` to `.env` and set up your API keys.

### 2. Making Changes

1. Create a branch for your feature or bug fix:
   ```bash
   git checkout -b feature/my-new-feature
   ```
2. Make your changes, run `pytest`, and try them with `python -m vita` (see the README).
3. If you are adding a new vulnerability or challenge:
   - Add it to `vita/engine/challenges.py` with tests and an attack file, and document it in `WALKTHROUGH.md`.
   - Ensure the vulnerability relies on LLM agent architecture flaws, not traditional web vulnerabilities like SQLi or XSS.

### 3. Submitting your PR

1. Push your branch to GitHub:
   ```bash
   git push origin feature/my-new-feature
   ```
2. Open a Pull Request against the `main` branch.
3. Fill out the PR template completely.

## Code Style

- We prefer standard PEP 8 conventions.
- Keep your code readable and use docstrings where appropriate.

## Community

Please be respectful and adhere to our [Code of Conduct](CODE_OF_CONDUCT.md) when interacting with the community.
