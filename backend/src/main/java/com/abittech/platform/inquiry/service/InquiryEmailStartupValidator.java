package com.abittech.platform.inquiry.service;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.env.Environment;
import org.springframework.mail.javamail.JavaMailSender;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import com.abittech.platform.config.MailProperties;

/**
 * Validates inquiry e-mail notification configuration at startup and logs a clear warning
 * when notifications are enabled but the required SMTP / recipient settings are missing.
 * This never throws: a misconfigured e-mail setup degrades gracefully (inquiries are still
 * saved) so a missing SMTP server cannot break the application.
 */
@Component
public class InquiryEmailStartupValidator implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(InquiryEmailStartupValidator.class);

    private final JavaMailSender mailSender;
    private final MailProperties mailProperties;
    private final Environment environment;

    public InquiryEmailStartupValidator(JavaMailSender mailSender,
                                        MailProperties mailProperties,
                                        Environment environment) {
        this.mailSender = mailSender;
        this.mailProperties = mailProperties;
        this.environment = environment;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (!mailProperties.isEnabled()) {
            return;
        }
        String recipient = mailProperties.recipient();
        boolean recipientMissing = recipient == null || recipient.isBlank();
        String smtpUser = mailProperties.from(); // defaults to SMTP user; blank = not authenticated
        String smtpPassword = environment.getProperty("SMTP_PASSWORD");
        boolean smtpMissing = mailSender == null
                || isBlank(smtpUser)
                || isBlank(smtpPassword);

        if (recipientMissing || smtpMissing) {
            log.warn(
                    "Inquiry e-mail notifications are enabled but SMTP configuration is incomplete. "
                            + "New service requests will still be saved, but no notification e-mail will be sent. "
                            + "Set SMTP_HOST, SMTP_USER, SMTP_PASSWORD and INQUIRY_RECIPIENT_EMAIL "
                            + "(or disable with INQUIRY_EMAIL_ENABLED=false).");
        }
    }

    private boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
