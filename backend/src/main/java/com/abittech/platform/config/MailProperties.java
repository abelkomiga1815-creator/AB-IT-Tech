package com.abittech.platform.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * SMTP e-mail settings used to notify the business when a visitor submits a service request.
 * Bound from {@code app.inquiry.email.*}.
 *
 * @param enabled     whether inquiry e-mail notifications are sent (default {@code true})
 * @param recipient   business inbox that receives the notification (required)
 * @param from        sender address; defaults to {@code spring.mail.username} when unset
 * @param fromName    sender name shown in the e-mail (default {@code AB IT Tech Solution})
 */
@ConfigurationProperties(prefix = "app.inquiry.email")
public record MailProperties(
        Boolean enabled,
        String recipient,
        String from,
        String fromName) {

    public boolean isEnabled() {
        return enabled == null || enabled;
    }

    public String fromNameOrDefault() {
        return fromName == null || fromName.isBlank() ? "AB IT Tech Solution" : fromName;
    }

    /** Whether a recipient is configured (value not exposed). */
    public boolean recipientConfigured() {
        return recipient != null && !recipient.isBlank();
    }

    /** Whether a sender address is configured (value not exposed). */
    public boolean fromConfigured() {
        return from != null && !from.isBlank();
    }
}
