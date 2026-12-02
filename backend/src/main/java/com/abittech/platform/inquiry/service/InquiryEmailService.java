package com.abittech.platform.inquiry.service;

import java.io.UnsupportedEncodingException;

import com.abittech.platform.config.MailProperties;
import com.abittech.platform.inquiry.entity.CustomerInquiry;
import jakarta.mail.MessagingException;
import jakarta.mail.internet.MimeMessage;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.env.Environment;
import org.springframework.mail.MailException;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.mail.javamail.MimeMessageHelper;
import org.springframework.stereotype.Service;

/**
 * Sends a professional e-mail notification to the business inbox whenever a new service
 * request (customer inquiry) is received.
 *
 * <p>Sending is best-effort: a failed delivery is logged but never prevents the request from
 * being saved or reported to the customer as received. Credentials are never logged.
 */
@Service
public class InquiryEmailService {

    private static final Logger log = LoggerFactory.getLogger(InquiryEmailService.class);

    private final JavaMailSender mailSender;
    private final MailProperties mailProperties;
    private final Environment environment;

    public InquiryEmailService(@Autowired(required = false) JavaMailSender mailSender,
                               MailProperties mailProperties,
                               Environment environment) {
        this.mailSender = mailSender;
        this.mailProperties = mailProperties;
        this.environment = environment;
    }

    /**
     * Sends a notification for {@code inquiry}. Failures are logged with safe diagnostics so the
     * administrator can investigate delivery problems without exposing credentials or customer
     * message content. The request is never lost: failures are logged and swallowed.
     */
    public void sendNewInquiryNotification(CustomerInquiry inquiry) {
        if (!mailProperties.isEnabled()) {
            log.info(
                    "Email notification disabled: inquiryId={}, recipient={}",
                    inquiry.getId(),
                    mailProperties.recipient());
            return;
        }
        if (!isConfigured()) {
            log.warn(
                    "Email notification skipped - SMTP not configured: inquiryId={}, recipient={}, "
                            + "mailSenderPresent={}, recipientConfigured={}, fromConfigured={}, "
                            + "passwordConfigured={}",
                    inquiry.getId(),
                    mailProperties.recipient(),
                    mailSender != null,
                    mailProperties.recipientConfigured(),
                    mailProperties.fromConfigured(),
                    smtpPasswordConfigured());
            return;
        }

        String serviceTitle = inquiry.getService() == null
                ? "Service request"
                : inquiry.getService().getName();
        String subject = "New Service Request – " + serviceTitle;

        log.info(
                "Email notification attempt started: inquiryId={}, recipient={}, subject={}",
                inquiry.getId(),
                recipient(),
                subject);

        try {
            MimeMessage message = mailSender.createMimeMessage();
            MimeMessageHelper helper = new MimeMessageHelper(message, false);
            helper.setFrom(senderAddress(), senderName());
            helper.setTo(recipient());
            helper.setReplyTo(inquiry.getEmail());
            helper.setSubject(subject);
            helper.setText(buildBody(inquiry, serviceTitle), false);
            mailSender.send(message);
            log.info("Email notification successfully sent: inquiryId={}, recipient={}, subject={}",
                    inquiry.getId(), recipient(), subject);
        } catch (MailException | MessagingException | UnsupportedEncodingException ex) {
            log.error(
                    "Email notification failed: inquiryId={}, recipient={}, exception={}, message={}",
                    inquiry.getId(),
                    recipient(),
                    ex.getClass().getSimpleName(),
                    safeMessage(ex));
        }
    }

    private static String safeMessage(Throwable ex) {
        String message = ex.getMessage();
        return message == null ? ex.getClass().getSimpleName() : message;
    }

    private boolean isConfigured() {
        return mailSender != null && mailProperties.isEnabled()
                && !isBlank(mailProperties.recipient())
                && !isBlank(mailProperties.from()); // authenticated SMTP sender (defaults to SMTP_USER)
    }

    private boolean isBlank(String value) {
        return value == null || value.isBlank();
    }

    /** Whether an SMTP password is present in the environment (value never exposed). */
    private boolean smtpPasswordConfigured() {
        String password = environment.getProperty("SMTP_PASSWORD");
        return password != null && !password.isBlank();
    }

    private String recipient() {
        return mailProperties.recipient();
    }

    private String senderAddress() {
        return mailProperties.from(); // guaranteed non-blank by isConfigured()
    }

    private String senderName() {
        return mailProperties.fromNameOrDefault();
    }

    private static String buildBody(CustomerInquiry inquiry, String serviceTitle) {
        String phone = inquiry.getPhone() == null ? "Not provided" : inquiry.getPhone();
        String submitted = inquiry.getCreatedAt() == null
                ? "not recorded"
                : inquiry.getCreatedAt().toString();

        return """
                New Service Request – %s

                AB IT TECH SOLUTIONS has received a new service request through the website.

                Reference ID: %s
                Submitted: %s

                Customer details:
                  Name: %s
                  E-mail: %s
                  Phone: %s

                Requested service: %s

                Message:
                %s

                You can review and manage this request in the admin panel.
                """.formatted(
                serviceTitle,
                inquiry.getId(),
                submitted,
                inquiry.getName(),
                inquiry.getEmail(),
                phone,
                serviceTitle,
                inquiry.getMessage());
    }
}
