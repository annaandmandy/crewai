# Researchgroup Crew

Welcome to the Researchgroup Crew project, powered by [crewAI](https://crewai.com). This template is designed to help you set up a multi-agent AI system with ease, leveraging the powerful and flexible framework provided by crewAI. Our goal is to enable your agents to collaborate effectively on complex tasks, maximizing their collective intelligence and capabilities.

## Installation

Ensure you have Python >=3.10 <3.14 installed on your system. This project uses [UV](https://docs.astral.sh/uv/) for dependency management and package handling, offering a seamless setup and execution experience.

First, if you haven't already, install `uv`. On Ubuntu, prefer `pipx` so you do not modify the system Python environment:

```bash
sudo apt update
sudo apt install pipx
pipx ensurepath
pipx install uv
```

Open a new terminal after `pipx ensurepath`, or run this once in the current terminal:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Confirm `uv` is available:

```bash
uv --version
```

Next, navigate to your project directory and install the dependencies. This project currently pins a CrewAI alpha version, so pre-releases must be allowed:

```bash
cd /home/annaandmandy/crewai/researchgroup
UV_PRERELEASE=allow uv sync
```

### Customizing

**Add your `OPENAI_API_KEY` into the `.env` file**

- Modify `src/researchgroup/config/agents.yaml` to define your agents
- Modify `src/researchgroup/config/tasks.yaml` to define your tasks
- Modify `src/researchgroup/crew.py` to add your own logic, tools and specific args
- Modify `src/researchgroup/main.py` to add custom inputs for your agents and tasks

## Running the Project

Run commands from the project root:

```bash
cd /home/annaandmandy/crewai/researchgroup
```

Recommended run command:

```bash
UV_PRERELEASE=allow uv run run_crew
```

Daily LLM research/news digest:

```bash
UV_PRERELEASE=allow uv run daily_digest
```

The daily digest discovers fresh LLM papers, news, tools, and GitHub projects;
stores candidates and selected items in SQLite; skips items already selected in
previous reports; and writes four Markdown reports:

```text
reports/YYYY-MM-DD/research.md
reports/YYYY-MM-DD/news.md
reports/YYYY-MM-DD/research.zh-TW.md
reports/YYYY-MM-DD/news.zh-TW.md
```

Multiple runs per day are stored under numbered run folders:

```text
reports/YYYY-MM-DD/1/research.md
reports/YYYY-MM-DD/1/news.md
reports/YYYY-MM-DD/1/research.zh-TW.md
reports/YYYY-MM-DD/1/news.zh-TW.md
reports/YYYY-MM-DD/2/...
```

The run ID format is:

```text
YYYY-MM-DD-1
YYYY-MM-DD-2
```

The local de-duplication database is stored at:

```text
data/researchgroup.sqlite
```

You can also run through the CrewAI CLI if the `crewai` command is installed:

```bash
UV_PRERELEASE=allow crewai run
```

This project uses a `src` layout. Do not run `python main.py` from the project root, and do not run `python main.py` inside `src/researchgroup`; those commands do not put the package root on Python's import path. If you want to run with Python directly, use:

```bash
PYTHONPATH=src uv run python -m researchgroup.main
```

If your terminal shows `(venv)` or `(base)`, that is a separate active environment. `uv` will create and use this project's own `.venv` directory. To avoid environment confusion, deactivate other environments before running:

```bash
deactivate 2>/dev/null || true
conda deactivate 2>/dev/null || true
```

Then run:

```bash
UV_PRERELEASE=allow uv run daily_digest
```

This command initializes the researchgroup Crew, assembling the agents and assigning them tasks as defined in your configuration.

The daily digest creates dated reports under `reports/` instead of a single root
`report.md` file.

### Scheduling

After `uv` is installed and the command works manually, you can schedule it with
cron. For example, to run every day at 8 AM:

```cron
0 8 * * * cd /home/annaandmandy/crewai/researchgroup && UV_PRERELEASE=allow uv run daily_digest
```

## Frontend AG-UI App

This repo also includes a Next.js frontend under `frontend/`. It uses
CopilotKit as the AG-UI runtime boundary: the UI talks to `/api/copilotkit`,
and the runtime exposes tools for listing reports, reading reports, and running
the CrewAI daily digest.

Install and run:

```bash
cd /home/annaandmandy/crewai/researchgroup/frontend
npm install
cp .env.example .env.local
npm run dev
```

Open:

```text
http://localhost:3000
```

The frontend expects the Python project root at:

```env
RESEARCHGROUP_ROOT=/home/annaandmandy/crewai/researchgroup
```

It also needs an OpenAI key for the CopilotKit chat runtime:

```env
OPENAI_API_KEY=...
```

Optional keys:

```env
GITHUB_TOKEN=...
SEMANTIC_SCHOLAR_API_KEY=...
```

The Copilot sidebar can use AG-UI tool calls to list/read local reports, run the
CrewAI daily digest, search papers through arXiv and Semantic Scholar, search
GitHub, and fetch public URLs.

The app shows each dated run, the four report files for that run, a table of
papers/news/tools already included in previous runs, and a Copilot sidebar that
can answer questions about saved reports and external research sources using
AG-UI tool calls.

## Understanding Your Crew

The researchgroup Crew is composed of multiple AI agents, each with unique roles, goals, and tools. These agents collaborate on a series of tasks, defined in `config/tasks.yaml`, leveraging their collective skills to achieve complex objectives. The `config/agents.yaml` file outlines the capabilities and configurations of each agent in your crew.

## Support

For support, questions, or feedback regarding the Researchgroup Crew or crewAI.
- Visit our [documentation](https://docs.crewai.com)
- Reach out to us through our [GitHub repository](https://github.com/joaomdmoura/crewai)
- [Join our Discord](https://discord.com/invite/X4JWnZnxPb)
- [Chat with our docs](https://chatg.pt/DWjSBZn)

Let's create wonders together with the power and simplicity of crewAI.
