package com.sectionpulse.api.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.io.Serializable;
import java.time.LocalDate;

@Entity
@Table(name = "fact_section_day")
public class SectionDay {
    @Embeddable
    public record Key(@Column(name = "section_id") Long sectionId, @Column(name = "run_date") LocalDate runDate)
            implements Serializable {}

    @EmbeddedId
    private Key id;
    @Column(name = "n_obs")
    private int observations;
    @Column(name = "n_added")
    private int observationsAdding;
    @Column(name = "sum_delay_added")
    private int sumDelayAdded;
    @Column(name = "median_delay_added")
    private int medianDelayAdded;

    @Column(name = "n_into_last_stop")
    private int intoLastStop;
    @Column(name = "sum_added_last_stop")
    private int sumAddedIntoLastStop;

    public Key getId() { return id; }
    public int getIntoLastStop() { return intoLastStop; }
    public int getSumAddedIntoLastStop() { return sumAddedIntoLastStop; }
    public int getObservations() { return observations; }
    public int getObservationsAdding() { return observationsAdding; }
    public int getSumDelayAdded() { return sumDelayAdded; }
    public int getMedianDelayAdded() { return medianDelayAdded; }
}
