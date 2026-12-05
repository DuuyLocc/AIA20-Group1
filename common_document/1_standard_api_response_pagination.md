# COMMON MODULE: STANDARD API RESPONSE & PAGINATION

| Document Info | Details |
| :--- | :--- |
| **Module** | `com.project.common.web.response` |
| **Tech Stack** | Java 17+, Spring Boot 3.x, Lombok |
| **Purpose** | Standardize the JSON response structure across the entire system (Success, Error, Paging). |

---

## 1. Objective
Ensure that every API response returned to the Client (Web/Mobile) follows a unified format, allowing the Frontend to easily parse data, catch errors, and display notifications (Toasts/Alerts).

## 2. Standard JSON Structure

### 2.1. Success Case (Single Object / List)
```json
{
  "success": true,
  "code": "SUCCESS",
  "message": "Operation completed successfully",
  "timestamp": "2026-11-14T12:00:00Z",
  "data": {
    "access_token": "eyJhbGciOiJIUzI1Ni...",
    "token_type": "Bearer"
  }
}
```

### 2.2. Pagination Case
```json
{
  "success": true,
  "code": "SUCCESS",
  "message": "Data retrieved successfully",
  "timestamp": "2026-11-14T12:00:00Z",
  "data": {
    "content": [ ... ],
    "page_no": 1,
    "page_size": 10,
    "total_elements": 100,
    "total_pages": 10,
    "last": false
  }
}
```

---

## 3. Java Class Design (`ApiResponse.java`)

```java
package com.project.common.web.response;

import com.fasterxml.jackson.annotation.JsonInclude;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.Instant;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@JsonInclude(JsonInclude.Include.NON_NULL)
public class ApiResponse<T> {

    private boolean success;
    private String code;
    private String message;
    
    @Builder.Default
    private Instant timestamp = Instant.now();
    
    private T data;
    private Object errors; // Used for detailed field-level validation errors

    public static <T> ApiResponse<T> ok(T data) {
        return ApiResponse.<T>builder()
                .success(true)
                .code("SUCCESS")
                .message("Success")
                .data(data)
                .build();
    }

    public static <T> ApiResponse<T> ok(T data, String message) {
        return ApiResponse.<T>builder()
                .success(true)
                .code("SUCCESS")
                .message(message)
                .data(data)
                .build();
    }

    public static <T> ApiResponse<T> error(String code, String message) {
        return ApiResponse.<T>builder()
                .success(false)
                .code(code)
                .message(message)
                .build();
    }

    public static <T> ApiResponse<T> error(String code, String message, Object errors) {
        return ApiResponse.<T>builder()
                .success(false)
                .code(code)
                .message(message)
                .errors(errors)
                .build();
    }
}
```

## 4. Standard Pagination Design (`PageResponse.java`)

```java
package com.project.common.web.response;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import org.springframework.data.domain.Page;

import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class PageResponse<T> {
    private List<T> content;
    private int pageNo;
    private int pageSize;
    private long totalElements;
    private int totalPages;
    private boolean last;

    public static <T> PageResponse<T> from(Page<T> page) {
        return PageResponse.<T>builder()
                .content(page.getContent())
                .pageNo(page.getNumber() + 1) // Convert 0-based to 1-based
                .pageSize(page.getSize())
                .totalElements(page.getTotalElements())
                .totalPages(page.getTotalPages())
                .last(page.isLast())
                .build();
    }
}
```