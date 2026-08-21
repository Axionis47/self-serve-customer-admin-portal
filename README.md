# Self-Serve Customer Admin Portal

Relay gives a customer IT team one place to publish prompt and configuration revisions, restore an earlier revision, and investigate a request by inspecting its trace. A trace shows the steps a request took, where it failed, and how long each step took.

## Why it matters now

After an AI pilot, customer administrators need control over deployments and a way to investigate failures without waiting for the vendor. Microsoft Copilot Studio documents role-based governance and centralized observability for deployed agents. Here, a tenant admin can publish a change, see who made it, and restore an earlier version while a viewer can inspect the same tenant's history without editing it. [Microsoft Copilot Studio governance](https://learn.microsoft.com/en-us/microsoft-copilot-studio/security-and-governance)

## Run it locally

Use Python 3.12 and Node.js 24. Run the following from this project folder.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci
npm run build
.venv/bin/python -m uvicorn portal.bootstrap:create_app --factory --host 127.0.0.1 --port 8012
```

Open `http://127.0.0.1:8012` and choose **Maya Chen** to sign in as a Meridian Supply admin. The demo uses a local SQLite database initialized from the [version fixture](fixtures/versions.json). Set `RELAY_DB_PATH` before starting the server to use a different database.

1. On a fresh database, edit the Meridian prompt and publish it. Version 4 appears with Maya as the actor. Recover version 3 from history. The recovery appends version 5 and keeps the prior entries available for inspection.
2. Open the traces view and filter for errors. Select a result to see its duration, spans, and safe attributes.
3. Switch to **Elliot Stone**, a Meridian viewer, to inspect history with read-only access. Switch to **Riley Brooks** to see Juniper Logistics traces and revisions.

## Follow a publication

1. [The React version editor](web/Versions.tsx) sends the edited content and the version number it was based on.
2. [The HTTP adapter](portal/adapters/inbound/http.py) resolves the session to a server-side actor and invokes `Admin.publish_prompt` or `Admin.publish_config`. [The application](portal/application/admin.py) checks the actor's edit permission and constructs a revision with the actor name, timestamp, and new version. [The domain](portal/domain/admin.py) validates the content.
3. [The SQLite adapter](portal/adapters/outbound/sqlite.py) checks the expected version and appends the revision in one transaction. If another administrator has already published, the API returns HTTP 409 so the editor can refresh and resolve the conflict.
4. The same tenant boundary applies to trace inspection. [The OTLP adapter](portal/adapters/outbound/otlp.py) reads [the seeded trace export](fixtures/traces.json) and exposes only approved span attributes, including duration and usage fields. [OpenTelemetry Protocol](https://opentelemetry.io/docs/specs/otlp/)

Rollback uses the same write path as publishing. It copies the chosen revision into a new version and records which version was restored.

## Engineering decisions

Store each revision with its author and time. Compare the expected version inside the write transaction. If another administrator published first, return a conflict. Rollback appends a new revision with the restored content. The tests send concurrent edits and verify that exactly one succeeds.

## Adjacent use cases

Customer IT could manage document retrieval settings. Reuse permissions, version history, and rollback. Add a retrieval settings schema and an adapter that applies revisions to the running service.

## Verify it

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -v
npm run build
```

The frontend build and all seven HTTP integration tests passed. A local Chromium check exercised sign-in, publish, rollback, trace filtering and detail, viewer controls, and the mobile layout. A separate local API check sent two concurrent prompt edits against version 3. One published version 4 and the other returned HTTP 409. The same check exercised rollback, configuration validation, error filtering, cross-tenant trace denial, and viewer write denial against a fresh database.

## Integration boundary

The local demo uses fictional accounts, SQLite, and an OTLP JSON trace fixture. Publishing updates the portal's version history. A deployment integration needs a trusted OIDC identity adapter, tenant-scoped access to a live trace backend, and a consumer that applies published versions to the running service.

## Project record

The local implementation was first verified on November 25, 2026. The initial commit uses August 21, 2026 as a retrospective portfolio date.
