# COMMON MODULE: SECURITY, JWT & SESSION MANAGEMENT

| Document Info | Details |
| :--- | :--- |
| **Module** | `com.project.common.security` |
| **Tech Stack** | Spring Security 6, JJWT (`io.jsonwebtoken`), Redis (optional for account lockout) |
| **Purpose** | Provide JWT authentication filters, password hashing, current user context retrieval, and `Remember Me` (30 days) support. |

---

## 1. JWT Configuration Properties (`JwtProperties.java`)

```java
package com.project.common.security;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Data
@Configuration
@ConfigurationProperties(prefix = "app.security.jwt")
public class JwtProperties {
    private String secretKey;
    private long accessTokenExpirationMs = 86400000L; // Default 1 day (24h)
    private long rememberMeExpirationMs = 2592000000L; // 30 days (Per AUTH_01 specification)
}
```

---

## 2. JWT Token Generation & Validation Utility (`JwtTokenProvider.java`)

```java
package com.project.common.security;

import io.jsonwebtoken.*;
import io.jsonwebtoken.io.Decoders;
import io.jsonwebtoken.security.Keys;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import javax.crypto.SecretKey;
import java.util.Date;
import java.util.Map;

@Slf4j
@Component
@RequiredArgsConstructor
public class JwtTokenProvider {

    private final JwtProperties jwtProperties;

    private SecretKey getSigningKey() {
        byte[] keyBytes = Decoders.BASE64.decode(jwtProperties.getSecretKey());
        return Keys.hmacShaKeyFor(keyBytes);
    }

    public String generateToken(String subject, Map<String, Object> claims, boolean rememberMe) {
        long expirationTime = rememberMe 
                ? jwtProperties.getRememberMeExpirationMs() 
                : jwtProperties.getAccessTokenExpirationMs();

        Date now = new Date();
        Date expiryDate = new Date(now.getTime() + expirationTime);

        return Jwts.builder()
                .claims(claims)
                .subject(subject)
                .issuedAt(now)
                .expiration(expiryDate)
                .signWith(getSigningKey())
                .compact();
    }

    public String getSubjectFromToken(String token) {
        return Jwts.parser()
                .verifyWith(getSigningKey())
                .build()
                .parseSignedClaims(token)
                .getPayload()
                .getSubject();
    }

    public boolean validateToken(String token) {
        try {
            Jwts.parser().verifyWith(getSigningKey()).build().parseSignedClaims(token);
            return true;
        } catch (JwtException | IllegalArgumentException e) {
            log.warn("Invalid JWT token: {}", e.getMessage());
            return false;
        }
    }
}
```

---

## 3. Current User Context Utility (`SecurityUtils.java`)

Allows any Service layer component to retrieve the currently authenticated `userId` or `email` without passing it through method parameters.

```java
package com.project.common.security;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import java.util.Optional;

public final class SecurityUtils {

    private SecurityUtils() {}

    public static Optional<String> getCurrentUserEmail() {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null || !authentication.isAuthenticated() 
                || "anonymousUser".equals(authentication.getPrincipal())) {
            return Optional.empty();
        }
        return Optional.ofNullable(authentication.getName());
    }
}
```

---

## 4. Mandatory Security Rules
1. **Password Hashing:** Use `BCryptPasswordEncoder` with `strength = 12`. Never store passwords in plain text or use weak hashes like MD5/SHA1.
2. **Account-level Brute-force Protection (`BR-02`):** Use Redis to store the key `login:fail:{normalizedEmail}` with a 15-minute TTL. Increment it on each failed credential attempt. On the fifth failed attempt (`count >= 5`), return `ACCOUNT_TEMPORARILY_LOCKED` and reject further login attempts for that account until the window expires. Clear the account counter after a successful login.
3. **IP-level Rate Limiting (`BR-06`):** Independently count failed credential attempts by source IP in a 15-minute window. After 10 failures, reject subsequent login requests from that IP until the window expires with `LOGIN_RATE_LIMITED` (HTTP 429). Obtain the source IP only from the direct connection or explicitly trusted proxies; do not trust arbitrary forwarded-IP headers.
4. **Email Normalization (`BR-05`):** Trim leading/trailing whitespace and normalize Email case before account lookup and account-level rate-limit key generation. Preserve the password exactly as submitted; never trim or case-normalize it.
5. **Email Verification (`BR-07`):** Require a verified Email for login. Check credential validity before returning the unverified status so an invalid password receives the generic invalid-credentials response.
6. **New-device Notification (`BR-08`):** Accept a client-generated random UUID in `X-Device-Id`, scoped to a browser/app installation. After a successful login from an unrecognized device ID, send an email alert to the account's registered Email without blocking login. Notification delivery failure must not invalidate login; record the failure for retry without logging credentials or tokens. Do not use device fingerprinting or geolocation for this rule.
7. **Password Expiration (`BR-09`):** Track the password's last-change timestamp and treat it as expired after 90 days. Update the timestamp only when a password change succeeds. An expired password must not receive a normal-access token; require a password change before granting normal access.
8. **Registration & Email Verification (`AUTH_03`):** Create new accounts in `PENDING_VERIFICATION` and allow normal login only after the Email is verified. Use a random, single-use verification token with a 24-hour expiry; store only its hash, invalidate earlier tokens when issuing a replacement, and never write tokens to logs. Activate the account only after successful verification.
9. **Registration Privacy & Resend Limits (`AUTH_03`):** Return the same generic registration/resend response whether an Email is new, already active, or pending verification. Limit verification email delivery to 3 messages per normalized Email per hour. Email delivery failures must not activate the account; record them for retry.
10. **Password Reset (`AUTH_02`):** Return the same generic response for eligible and ineligible Email addresses. Issue reset links only to active accounts with verified Email; use a random single-use token with a 30-minute expiry, store only its hash, invalidate earlier tokens when issuing a replacement, and never write tokens to logs. Limit reset email delivery to 3 messages per normalized Email per hour without changing the generic response. On successful reset, update the password-change timestamp and invalidate existing refresh-token sessions; access-token revocation requires an explicitly implemented mechanism.