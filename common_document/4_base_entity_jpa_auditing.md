# COMMON MODULE: BASE ENTITY & JPA AUDITING

| Document Info | Details |
| :--- | :--- |
| **Module** | `com.project.common.persistence` |
| **Tech Stack** | Spring Data JPA, Hibernate |
| **Purpose** | Automate auditing of creation/modification timestamps, creator/modifier identities, and support Soft Delete across all database tables. |

---

## 1. JPA Auditing Configuration (`JpaAuditingConfig.java`)

```java
package com.project.common.persistence;

import com.project.common.security.SecurityUtils;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

import java.util.Optional;

@Configuration
@EnableJpaAuditing(auditorAwareRef = "auditorProvider")
public class JpaAuditingConfig {

    @Bean
    public AuditorAware<String> auditorProvider() {
        return () -> SecurityUtils.getCurrentUserEmail().or(() -> Optional.of("SYSTEM"));
    }
}
```

---

## 2. Shared Base Entity (`BaseEntity.java`)

All domain entities (e.g., `User`, `Role`, `Order`) must extend this class to ensure data consistency.

```java
package com.project.common.persistence;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.Setter;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.io.Serializable;
import java.time.Instant;

@Getter
@Setter
@MappedSuperclass
@EntityListeners(AuditingEntityListener.class)
public abstract class BaseEntity implements Serializable {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    @Column(name = "updated_at")
    private Instant updatedAt;

    @CreatedBy
    @Column(name = "created_by", length = 100, updatable = false)
    private String createdBy;

    @LastModifiedBy
    @Column(name = "updated_by", length = 100)
    private String updatedBy;

    @Column(name = "is_deleted", nullable = false)
    private boolean deleted = false;
}
```

---

## 3. Soft Delete Implementation Guide
When implementing entities extending `BaseEntity`, use Hibernate annotations to automatically filter out soft-deleted records:

```java
@Entity
@Table(name = "users")
@SQLDelete(sql = "UPDATE users SET is_deleted = true WHERE id = ?")
@SQLRestriction("is_deleted = false") // Hibernate 6.3+ (replaces @Where)
public class User extends BaseEntity {
    // User entity fields...
}
```