package com.sectionpulse.api.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import java.lang.reflect.Type;
import org.springframework.http.HttpOutputMessage;
import org.springframework.http.converter.HttpMessageNotWritableException;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.stereotype.Component;
import org.springframework.web.context.request.RequestAttributes;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.servlet.HandlerMapping;

/** The usual JSON converter, plus a timer for turning a response into bytes and writing it. */
@Component
public class TimedJsonConverter extends MappingJackson2HttpMessageConverter {
    private final MeterRegistry meters;

    TimedJsonConverter(ObjectMapper mapper, MeterRegistry meters) {
        super(mapper);
        this.meters = meters;
    }

    @Override
    protected void writeInternal(Object object, Type type, HttpOutputMessage out)
            throws IOException, HttpMessageNotWritableException {
        Timer.Sample sample = Timer.start(meters);
        try {
            super.writeInternal(object, type, out);
        } finally {
            RequestAttributes request = RequestContextHolder.getRequestAttributes();
            Object uri = request == null ? null : request.getAttribute(
                    HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE, RequestAttributes.SCOPE_REQUEST);
            sample.stop(meters.timer("sectionpulse.serialize", "uri", uri == null ? "other" : uri.toString()));
        }
    }
}
