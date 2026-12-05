# COMMON MODULE: GLOBAL EXCEPTION HANDLING & ERROR CODES

| Document Info | Details |
| :--- | :--- |
| **Module** | `com.project.common.exception` |
| **Tech Stack** | Spring Web (`@RestControllerAdvice`), Bean Validation |
| **Purpose** | Centrally catch and handle all exceptions (Business, Validation, System), directly mapping to Business Rules (such as `BR-01` to `BR-04`). |

---

## 1. Standard Error Code Definition (`ErrorCode.java`)

Use an `Enum` to centrally manage all error codes, HTTP statuses, and default messages.

```java
package com.project.common.exception;

import lombok.Getter;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;

@Getter
@RequiredArgsConstructor
public enum ErrorCode {

    // System Errors (5xx)
    INTERNAL_SERVER_ERROR("SYS_500", "The system is currently busy, please try again later.", HttpStatus.INTERNAL_SERVER_ERROR),
    
    // Validation & Request Errors (400)
    VALIDATION_ERROR("REQ_400", "Invalid input data.", HttpStatus.BAD_REQUEST),
    INVALID_JSON_FORMAT("REQ_401", "Malformed JSON request.", HttpStatus.BAD_REQUEST),

    // Authentication & Authorization Errors (AUTH_01 and AUTH_03)
    INVALID_CREDENTIALS("AUTH_001", "Incorrect email or password. Please try again.", HttpStatus.UNAUTHORIZED),
    ACCOUNT_TEMPORARILY_LOCKED("AUTH_002", "Too many failed attempts. Please try again in 15 minutes.", HttpStatus.LOCKED),
    ACCOUNT_INACTIVE_OR_BANNED("AUTH_003", "Your account has been locked. Please contact customer support.", HttpStatus.FORBIDDEN),
    TOKEN_EXPIRED("AUTH_004", "Your session has expired.", HttpStatus.UNAUTHORIZED),
    ACCESS_DENIED("AUTH_005", "You do not have permission to access this resource.", HttpStatus.FORBIDDEN),
    LOGIN_RATE_LIMITED("AUTH_006", "Too many login attempts from this IP. Please try again later.", HttpStatus.TOO_MANY_REQUESTS),
    EMAIL_NOT_VERIFIED("AUTH_007", "Please verify your email address before signing in.", HttpStatus.FORBIDDEN),
    PASSWORD_EXPIRED("AUTH_008", "Your password has expired. Please change it to continue.", HttpStatus.FORBIDDEN),
    EMAIL_VERIFICATION_TOKEN_INVALID("AUTH_009", "The verification link is invalid or has expired.", HttpStatus.BAD_REQUEST),
    PASSWORD_RESET_TOKEN_INVALID("AUTH_010", "The password reset link is invalid or has expired.", HttpStatus.BAD_REQUEST);

    private final String code;
    private final String defaultMessage;
    private final HttpStatus httpStatus;
}
```

---

## 2. Custom Business Exception (`AppException.java`)

```java
package com.project.common.exception;

import lombok.Getter;

@Getter
public class AppException extends RuntimeException {
    private final ErrorCode errorCode;
    private final String customMessage;

    public AppException(ErrorCode errorCode) {
        super(errorCode.getDefaultMessage());
        this.errorCode = errorCode;
        this.customMessage = errorCode.getDefaultMessage();
    }

    public AppException(ErrorCode errorCode, String customMessage) {
        super(customMessage);
        this.errorCode = errorCode;
        this.customMessage = customMessage;
    }
}
```

---

## 3. Global Exception Handler (`GlobalExceptionHandler.java`)

```java
package com.project.common.exception;

import com.project.common.web.response.ApiResponse;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.HashMap;
import java.util.Map;

@Slf4j
@RestControllerAdvice
public class GlobalExceptionHandler {

    // 1. Handle Business Rule Exceptions
    @ExceptionHandler(AppException.class)
    public ResponseEntity<ApiResponse<Void>> handleAppException(AppException ex) {
        ErrorCode errorCode = ex.getErrorCode();
        log.warn("Business Exception [{}]: {}", errorCode.getCode(), ex.getCustomMessage());
        
        ApiResponse<Void> response = ApiResponse.error(errorCode.getCode(), ex.getCustomMessage());
        return ResponseEntity.status(errorCode.getHttpStatus()).body(response);
    }

    // 2. Handle Bean Validation Exceptions (@Valid)
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiResponse<Void>> handleValidationException(MethodArgumentNotValidException ex) {
        Map<String, String> fieldErrors = new HashMap<>();
        for (FieldError error : ex.getBindingResult().getFieldErrors()) {
            fieldErrors.put(error.getField(), error.getDefaultMessage());
        }

        ErrorCode errorCode = ErrorCode.VALIDATION_ERROR;
        ApiResponse<Void> response = ApiResponse.error(
                errorCode.getCode(),
                errorCode.getDefaultMessage(),
                fieldErrors
        );
        return ResponseEntity.status(errorCode.getHttpStatus()).body(response);
    }

    // 3. Handle Uncaught System Exceptions (BR-04)
    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiResponse<Void>> handleUncaughtException(Exception ex) {
        log.error("Unhandled System Exception: ", ex);
        ErrorCode errorCode = ErrorCode.INTERNAL_SERVER_ERROR;
        
        ApiResponse<Void> response = ApiResponse.error(errorCode.getCode(), errorCode.getDefaultMessage());
        return ResponseEntity.status(errorCode.getHttpStatus()).body(response);
    }
}
```