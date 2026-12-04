FROM python:3.14-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /usr/local/bin/

# netifaces needs a compiler; nodemon reloads bind-mounted Python source.
RUN apt-get update -o APT::Update::Error-Mode=any \
    && apt-get install -y --no-install-recommends build-essential npm \
    && npm install -g nodemon@3.1.11 \
    && rm -rf /var/lib/apt/lists/*

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/opt/venv/bin:$PATH"
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-install-project
RUN /opt/venv/bin/python -c "import ucapi, ucapi_framework, psnawp_api, playdirector, pyremoteplay, Cryptodome"
COPY . .

ENV UC_DISABLE_MDNS_PUBLISH="false" \
    UC_MDNS_LOCAL_HOSTNAME="" \
    UC_INTEGRATION_INTERFACE="0.0.0.0" \
    UC_INTEGRATION_HTTP_PORT="9090" \
    UC_CONFIG_HOME="/config"
CMD ["/opt/venv/bin/python", "-u", "intg-psn/driver.py"]
