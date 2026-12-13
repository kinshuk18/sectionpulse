package com.sectionpulse.api;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sectionpulse.api.config.AppProperties;
import com.sectionpulse.api.forecast.ModelClientProbe;
import java.io.IOException;
import java.net.ServerSocket;
import org.junit.jupiter.api.Test;

class ModelClientTimeoutTest {

    private static AppProperties props(int port) {
        return new AppProperties(null, new AppProperties.Model("http://127.0.0.1:" + port, 200, 300), null, null, null);
    }

    @Test
    void silentServiceTimesOutInsteadOfHanging() throws IOException {
        try (ServerSocket silent = new ServerSocket(0)) { // accepts, never answers
            long start = System.nanoTime();
            assertEquals(false, ModelClientProbe.answers(props(silent.getLocalPort())));
            assertEquals(true, (System.nanoTime() - start) / 1_000_000 < 3000);
        }
    }

    @Test
    void closedPortGivesNoAnswer() throws IOException {
        int port;
        try (ServerSocket s = new ServerSocket(0)) {
            port = s.getLocalPort();
        }
        assertEquals(false, ModelClientProbe.answers(props(port)));
    }
}
