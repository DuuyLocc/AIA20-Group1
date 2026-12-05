# Developer Summary - [Feature Code]

## Metadata

| Item | Value |
| :--- | :--- |
| Source document | `[filename]` |
| Source status / update date | `[status / date]` |
| Referenced documents | `[resolved common documents]` |
| Generated at | `[timestamp]` |

## 1. Overview and Main Flow

- **Purpose:** `[source-backed summary]`
- **Actors and scope:** `[source-backed summary]`
- **Main flow:** `[ordered steps]`

## 2. UI and Field Specifications

| Field / component | Type | Required | Behavior / constraint | Source |
| :--- | :--- | :--- | :--- | :--- |
| `[name]` | `[type]` | `[yes/no]` | `[documented behavior]` | `[section]` |

## 3. Validation Rules

| Field | Condition | Exact message | Source |
| :--- | :--- | :--- | :--- |
| `[field]` | `[condition]` | `[message]` | `[section]` |

## 4. API Contract

### Request

- **Method and endpoint:** `[method] [path]`
- **Headers:** `[documented headers]`
- **Request body:**

```json
{}
```

### Responses

| Condition | HTTP status | Code | Response / message | Source |
| :--- | :-: | :--- | :--- | :--- |
| `[condition]` | `[status]` | `[code]` | `[documented behavior]` | `[section]` |

## 5. Business Rules and Common Modules

| Rule | Required behavior | Common module / class | Source |
| :--- | :--- | :--- | :--- |
| `[BR-xx]` | `[documented behavior]` | `[documented module or none]` | `[section]` |

## 6. Open Questions and Missing Information

- `[Question or "None identified from supplied documents"]`

Only state facts supported by the source documents. Do not infer implementation details or invent missing status codes.
