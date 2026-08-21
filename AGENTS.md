# Self-Serve Customer Admin Portal

Build a tenant-scoped web app where customer IT can manage prompts, inspect OpenTelemetry traces, and update deployment configuration.

- Enforce read and edit permissions on the server. Version prompt and configuration changes with the actor and timestamp, and support rollback. Validate updates and detect conflicting concurrent edits.
- Show trace status, latency, and related spans using data scoped to the tenant. Redact sensitive trace attributes before display.
- Verify tenant isolation, permissions, prompt publishing and rollback, trace filtering, and conflicting configuration updates with sample tenants.

## Required architecture

Use hexagonal architecture (ports and adapters). Keep policy in the domain and coordinate use cases in the application. Keep external I/O in adapters. Dependencies point toward the domain.

Keep tenant authorization and versioning rules in server-side use cases. Treat UI routes and API handlers as inbound adapters. Put prompt and configuration storage, identity verification, and trace queries behind outbound ports.

## Test data

Generate traces with the OpenTelemetry Demo, and create a small tenant-tagged trace set for tenant isolation checks. Seed two fictional tenants, viewer and admin accounts, prompt versions, and conflicting configuration edits to check access, publishing, and rollback. [OpenTelemetry Demo](https://opentelemetry.io/docs/demo/)

## Repository demos

Use synthetic fixtures. Keep credentials and customer data out of version control. Record which checks ran and which integrations require a live environment.
