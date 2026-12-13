package com.sectionpulse.api.insights;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

/**
 * The summaries over credible sections, exactly as ml/officer_views.py wrote them. Read once at
 * start: restart the API after rebuilding the reports.
 */
@Service
public class InsightsService {
    public record Card(int days, long trainRuns, int trains, double minutesPerTrainRun, double shareOfDays) {}

    private final JsonNode views;
    private final JsonNode cards;

    InsightsService(ObjectMapper mapper, @Value("${sectionpulse.insights.dir}") String dir) throws IOException {
        views = mapper.readTree(Path.of(dir, "officer_views.json").toFile());
        cards = mapper.readTree(Path.of(dir, "section_cards.json").toFile()).required("cards");
    }

    public JsonNode view(String name) {
        return views.required(name);
    }

    /** Empty for a section that is flagged as suspect, unranked, or has too small a sample. */
    public Optional<Card> card(String from, String to) {
        return Optional.ofNullable(cards.get(from + "|" + to)).map(c -> new Card(c.get(0).asInt(),
                c.get(1).asLong(), c.get(2).asInt(), c.get(3).asDouble(), c.get(4).asDouble()));
    }

    /** The one plain sentence shown on a section card. */
    public static String sentence(Card c, String fromName, String toName) {
        double minutes = c.minutesPerTrainRun();
        return String.format(Locale.ENGLISH,
                "Between %s and %s, a train %s %.1f minutes on average; delay was added on %d%% of %d days, "
                        + "based on %,d train runs by %d different trains.",
                fromName, toName, minutes < 0 ? "made up" : "lost", Math.abs(minutes),
                Math.round(c.shareOfDays() * 100), c.days(), c.trainRuns(), c.trains());
    }
}
