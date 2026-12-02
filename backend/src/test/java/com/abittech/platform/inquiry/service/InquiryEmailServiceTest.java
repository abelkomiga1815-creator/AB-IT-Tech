package com.abittech.platform.inquiry.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Instant;
import java.util.Properties;
import java.util.UUID;

import com.abittech.platform.config.MailProperties;
import com.abittech.platform.inquiry.entity.CustomerInquiry;
import jakarta.mail.Message;
import jakarta.mail.Session;
import jakarta.mail.internet.MimeMessage;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.core.env.Environment;
import org.springframework.mail.MailException;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.test.util.ReflectionTestUtils;

@ExtendWith(MockitoExtension.class)
class InquiryEmailServiceTest {

    @Mock
    private JavaMailSender mailSender;

    @Mock
    private MailProperties mailProperties;

    @Mock
    private Environment environment;

    @InjectMocks
    private InquiryEmailService service;

    private CustomerInquiry inquiry() {
        CustomerInquiry inquiry = new CustomerInquiry("Jane Doe", "jane@example.com",
                "+255 712 345 678", "We need a website for our company.");
        ReflectionTestUtils.setField(inquiry, "id",
                UUID.fromString("11111111-1111-1111-1111-111111111111"));
        ReflectionTestUtils.setField(inquiry, "createdAt", Instant.parse("2026-11-25T10:00:00Z"));
        return inquiry;
    }

    private void configured(String recipient, String from) {
        when(mailProperties.isEnabled()).thenReturn(true);
        when(mailProperties.recipient()).thenReturn(recipient);
        when(mailProperties.from()).thenReturn(from);
        MimeMessage mimeMessage = new MimeMessage(Session.getDefaultInstance(new Properties()));
        when(mailSender.createMimeMessage()).thenReturn(mimeMessage);
    }

    @Test
    void sendsNotificationWithRecipientSubjectBodyAndReplyTo() throws Exception {
        configured("business@example.com", "sender@gmail.com");

        service.sendNewInquiryNotification(inquiry());

        ArgumentCaptor<MimeMessage> captor = ArgumentCaptor.forClass(MimeMessage.class);
        verify(mailSender).send(captor.capture());
        MimeMessage sent = captor.getValue();

        assertThat(sent.getRecipients(Message.RecipientType.TO))
                .extracting(address -> address.toString())
                .containsExactly("business@example.com");
        // From is the authenticated SMTP sender, not the customer
        assertThat(sent.getFrom()[0].toString()).contains("sender@gmail.com");
        // Reply-To is the customer so "Reply" reaches them
        assertThat(sent.getReplyTo()[0].toString()).isEqualTo("jane@example.com");
        assertThat(sent.getSubject()).isEqualTo("New Service Request – Service request");

        String body = (String) sent.getContent();
        assertThat(body).contains("Jane Doe");
        assertThat(body).contains("jane@example.com");
        assertThat(body).contains("+255 712 345 678");
        assertThat(body).contains("Service request");
        assertThat(body).contains("11111111-1111-1111-1111-111111111111");
        assertThat(body).contains("2026-11-25T10:00:00Z");
        assertThat(body).contains("We need a website for our company.");
        // credentials never appear in the body
        assertThat(body).doesNotContain("SMTP_PASSWORD");
    }

    @Test
    void skipsWhenEmailDisabled() {
        when(mailProperties.isEnabled()).thenReturn(false);

        service.sendNewInquiryNotification(inquiry());

        verify(mailSender, never()).send(any(MimeMessage.class));
    }

    @Test
    void skipsWhenNoRecipientConfigured() {
        when(mailProperties.isEnabled()).thenReturn(true);
        when(mailProperties.recipient()).thenReturn("");

        service.sendNewInquiryNotification(inquiry());

        verify(mailSender, never()).send(any(MimeMessage.class));
    }

    @Test
    void skipsWhenNoAuthenticatedSenderConfigured() {
        when(mailProperties.isEnabled()).thenReturn(true);
        when(mailProperties.recipient()).thenReturn("business@example.com");
        when(mailProperties.from()).thenReturn("");

        service.sendNewInquiryNotification(inquiry());

        verify(mailSender, never()).send(any(MimeMessage.class));
    }

    @Test
    void omitsPhoneWhenNotProvided() throws Exception {
        configured("business@example.com", "sender@gmail.com");
        CustomerInquiry noPhone = new CustomerInquiry("Jane Doe", "jane@example.com",
                null, "We need a website.");
        ReflectionTestUtils.setField(noPhone, "id", UUID.randomUUID());
        ReflectionTestUtils.setField(noPhone, "createdAt", Instant.now());

        service.sendNewInquiryNotification(noPhone);

        ArgumentCaptor<MimeMessage> captor = ArgumentCaptor.forClass(MimeMessage.class);
        verify(mailSender).send(captor.capture());
        String body = (String) captor.getValue().getContent();
        assertThat(body).contains("Not provided");
    }

    @Test
    void doesNotPropagateMailFailure() {
        when(mailProperties.isEnabled()).thenReturn(true);
        when(mailProperties.recipient()).thenReturn("business@example.com");
        when(mailProperties.from()).thenReturn("sender@gmail.com");
        when(mailSender.createMimeMessage())
                .thenThrow(new MailException("connection refused") {});

        // Must not throw: the request is already saved and must not be lost.
        service.sendNewInquiryNotification(inquiry());
    }
}
