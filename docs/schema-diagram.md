# Database Schema (ER Diagram)

Before-and-after Entity-Relationship diagrams based on [`backend/app/models.py`](../backend/app/models.py), comparing the current schema (fixed `task_category` enum) with the proposed schema (custom `task_categories` table).

## Before (Current `models.py`)

Uses a fixed Postgres enum (`task_category`) shared across all families.

```mermaid
erDiagram
    care_recipients ||--o{ family_members : "has"
    care_recipients ||--o{ task_schedules : "has"
    care_recipients ||--o{ care_tasks : "has"
    care_recipients ||--o{ ai_interactions : "logs"

    task_schedules |o--o{ care_tasks : "generates daily"

    family_members |o--o{ care_tasks : "creates"
    family_members |o--o{ care_tasks : "completes"
    family_members |o--o{ ai_interactions : "asks"

    care_recipients {
        int id PK
        varchar name
        varchar display_name
        varchar timezone
    }

    family_members {
        int id PK
        int recipient_id FK
        varchar name
        varchar relation "nullable"
        varchar email UK "nullable"
        varchar password_hash "nullable"
    }

    task_schedules {
        int id PK
        int recipient_id FK
        varchar title
        task_category category "enum: medicine | appointment | call | other"
        time time_of_day
        text notes "nullable"
        boolean active
    }

    care_tasks {
        int id PK
        int recipient_id FK
        int schedule_id FK "nullable, unique with due_at"
        varchar title
        task_category category "enum: medicine | appointment | call | other"
        text notes "nullable"
        timestamptz due_at "unique with schedule_id"
        task_status status "enum: pending | done"
        timestamptz completed_at "nullable"
        int completed_by_id FK "nullable"
        int created_by_id FK "nullable"
        timestamptz created_at
        timestamptz updated_at
    }

    ai_interactions {
        int id PK
        int recipient_id FK
        int member_id FK "nullable"
        text question
        jsonb context
        text prompt "nullable"
        text answer
        varchar provider
        varchar model "nullable"
        varchar channel "text | voice"
        int stt_ms "nullable"
        varchar status
        text error "nullable"
        int first_token_ms "nullable"
        int latency_ms "nullable"
        int feedback "nullable (+1 / -1)"
        timestamptz created_at
    }
```

## After (With Custom `task_categories`)

Replaces the `task_category` enum with a per-family `task_categories` table referenced by `task_schedules` and `care_tasks`.

```mermaid
erDiagram
    care_recipients ||--o{ family_members : "has"
    care_recipients ||--o{ task_categories : "defines"
    care_recipients ||--o{ task_schedules : "has"
    care_recipients ||--o{ care_tasks : "has"
    care_recipients ||--o{ ai_interactions : "logs"

    task_categories ||--o{ task_schedules : "categorizes"
    task_categories ||--o{ care_tasks : "categorizes"

    task_schedules |o--o{ care_tasks : "generates daily"

    family_members |o--o{ task_categories : "creates"
    family_members |o--o{ care_tasks : "creates"
    family_members |o--o{ care_tasks : "completes"
    family_members |o--o{ ai_interactions : "asks"

    care_recipients {
        int id PK
        varchar name
        varchar display_name
        varchar timezone
    }

    family_members {
        int id PK
        int recipient_id FK
        varchar name
        varchar relation "nullable"
        varchar email UK "nullable"
        varchar password_hash "nullable"
    }

    task_categories {
        int id PK
        int recipient_id FK "unique with slug"
        varchar name
        varchar slug "unique with recipient_id"
        varchar icon
        boolean is_default
        int created_by_id FK "nullable"
        timestamptz created_at
    }

    task_schedules {
        int id PK
        int recipient_id FK
        int category_id FK "was task_category enum"
        varchar title
        time time_of_day
        text notes "nullable"
        boolean active
    }

    care_tasks {
        int id PK
        int recipient_id FK
        int schedule_id FK "nullable, unique with due_at"
        int category_id FK "was task_category enum"
        varchar title
        text notes "nullable"
        timestamptz due_at "unique with schedule_id"
        task_status status "enum: pending | done"
        timestamptz completed_at "nullable"
        int completed_by_id FK "nullable"
        int created_by_id FK "nullable"
        timestamptz created_at
        timestamptz updated_at
    }

    ai_interactions {
        int id PK
        int recipient_id FK
        int member_id FK "nullable"
        text question
        jsonb context
        text prompt "nullable"
        text answer
        varchar provider
        varchar model "nullable"
        varchar channel "text | voice"
        int stt_ms "nullable"
        varchar status
        text error "nullable"
        int first_token_ms "nullable"
        int latency_ms "nullable"
        int feedback "nullable (+1 / -1)"
        timestamptz created_at
    }
```

## Legend

- `||--o{`: One-to-many (required parent)
- `|o--o{`: Zero-or-one to many (nullable foreign key)

## Summary of Changes

- Added **`task_categories`** table (scoped per `recipient_id`, with unique `(recipient_id, slug)`).
- Replaced `category` (`task_category` enum) on **`task_schedules`** and **`care_tasks`** with `category_id` FK referencing `task_categories.id`.
