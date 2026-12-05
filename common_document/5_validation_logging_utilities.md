# COMMON MODULE: CUSTOM VALIDATION, LOGGING & UTILITIES

| Document Info | Details |
| :--- | :--- |
| **Module** | `com.project.common.util` & `com.project.common.aspect` |
| **Tech Stack** | Spring AOP, SLF4J / Logback, Jackson, Apache Commons |
| **Purpose** | Standardize input data sanitization (String trimming), API performance logging, and sensitive data masking. |

---

## 1. Field-level JSON String Trimming (`StringTrimDeserializer.java`)

Use trimming only for fields that require it (such as Email); do not register this as a global String deserializer. Passwords and tokens must be preserved exactly as submitted.

```java
package com.project.common.util;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.deser.std.StdScalarDeserializer;

import java.io.IOException;

public class StringTrimDeserializer extends StdScalarDeserializer<String> {

    public StringTrimDeserializer() {
        super(String.class);
    }

    @Override
    public String deserialize(JsonParser p, DeserializationContext ctxt) throws IOException {
        String value = p.getValueAsString();
        return (value != null) ? value.trim() : null;
    }
}
```

Apply the deserializer only to the Email field; normalize Email case separately before account lookup. Do not apply it to password fields.

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

@JsonDeserialize(using = StringTrimDeserializer.class)
private String email;
```

---

## 2. AOP API Performance Logging (`LoggingAspect.java`)

Automatically logs the execution time of methods in the Controller layer, making it easy to detect slow APIs or timeouts (`BR-04`).

```java
package com.project.common.aspect;

import lombok.extern.slf4j.Slf4j;
import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;
import org.springframework.stereotype.Component;

@Slf4j
@Aspect
@Component
public class LoggingAspect {

    @Around("within(@org.springframework.web.bind.annotation.RestController *)")
    public Object logExecutionTime(ProceedingJoinPoint joinPoint) throws Throwable {
        long start = System.currentTimeMillis();
        String methodName = joinPoint.getSignature().toShortString();

        try {
            Object result = joinPoint.proceed();
            long elapsedTime = System.currentTimeMillis() - start;
            
            if (elapsedTime > 2000) { // Warn if API execution exceeds 2 seconds
                log.warn("[SLOW API] {} executed in {} ms", methodName, elapsedTime);
            } else {
                log.info("[API] {} executed in {} ms", methodName, elapsedTime);
            }
            return result;
        } catch (Throwable ex) {
            long elapsedTime = System.currentTimeMillis() - start;
            log.error("[API ERROR] {} failed after {} ms with message: {}", methodName, elapsedTime, ex.getMessage());
            throw ex;
        }
    }
}
```

---

## 3. Sensitive Data Masking Utility (`MaskingUtils.java`)

Used when logging user information (Email, Phone Number) while complying with data privacy standards (GDPR / PDPA). Never log `password` or `access_token`.

```java
package com.project.common.util;

public final class MaskingUtils {

    private MaskingUtils() {}

    /**
     * Masks an email address: user@example.com -> u***@example.com
     */
    public static String maskEmail(String email) {
        if (email == null || !email.contains("@")) {
            return "***";
        }
        String[] parts = email.split("@");
        String name = parts[0];
        if (name.length() <= 1) {
            return "*@" + parts[1];
        }
        return name.charAt(0) + "***@" + parts[1];
    }
}
```

---

## 4. Standard Project Logging Rules

* **TRACE / DEBUG:** Detailed internal execution flow (enabled only in `dev` / `local` environments).
* **INFO:** Key business events (Successful login, order creation, etc.).
* **WARN:** Client-induced business errors (`AppException`, invalid password, validation failures).
* **ERROR:** Critical system errors (`NullPointerException`, DB/Redis connection failures, timeouts).