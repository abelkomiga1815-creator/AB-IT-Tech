package com.abittech.platform.config;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class MailPropertiesTest {

    @Test
    void defaults() {
        MailProperties properties = new MailProperties(null, null, null, null);

        assertThat(properties.isEnabled()).isTrue(); // enabled defaults to true
        assertThat(properties.fromNameOrDefault()).isEqualTo("AB IT Tech Solution");
    }

    @Test
    void explicitValuesAreRespected() {
        MailProperties properties = new MailProperties(
                false,
                "abelkomiga1815@gmail.com",
                "sender@gmail.com",
                "AB IT Tech Solution");

        assertThat(properties.isEnabled()).isFalse();
        assertThat(properties.recipient()).isEqualTo("abelkomiga1815@gmail.com");
        assertThat(properties.from()).isEqualTo("sender@gmail.com");
        assertThat(properties.fromNameOrDefault()).isEqualTo("AB IT Tech Solution");
    }
}
