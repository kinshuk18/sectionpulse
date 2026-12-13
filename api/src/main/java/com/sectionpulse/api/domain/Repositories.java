package com.sectionpulse.api.domain;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import org.springframework.data.domain.Limit;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public final class Repositories {
    private Repositories() {}

    public interface Stations extends JpaRepository<Station, String> {
        @Query("select distinct s.zone from Station s where s.zone is not null order by s.zone")
        List<String> zones();
    }

    public interface Trains extends JpaRepository<Train, String> {
        @Query("select t from Train t where t.trainNo like concat(:q, '%') "
                + "or upper(t.name) like concat('%', upper(:q), '%') order by t.trainNo")
        List<Train> search(@Param("q") String q, Limit limit);
    }

    public interface TrainStops extends JpaRepository<TrainStop, TrainStop.Key> {
        List<TrainStop> findByTrainNoOrderByStationNo(String trainNo);
    }

    public interface Sections extends JpaRepository<Section, Long> {
        Optional<Section> findByFromCodeAndToCode(String fromCode, String toCode);
    }

    public interface SectionDays extends JpaRepository<SectionDay, SectionDay.Key> {
        @Query("select d from SectionDay d where d.id.sectionId = :id "
                + "and d.id.runDate between :from and :to order by d.id.runDate")
        List<SectionDay> series(@Param("id") long sectionId, @Param("from") LocalDate from,
                                @Param("to") LocalDate to);
    }
}
