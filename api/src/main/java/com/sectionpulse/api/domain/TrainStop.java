package com.sectionpulse.api.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.Table;
import java.io.Serializable;

@Entity
@Table(name = "dim_train_stop")
@IdClass(TrainStop.Key.class)
public class TrainStop {
    public record Key(String trainNo, Integer stationNo) implements Serializable {}

    @Id
    @Column(name = "train_no")
    private String trainNo;
    @Id
    @Column(name = "station_no")
    private Integer stationNo;
    @Column(name = "station_code")
    private String stationCode;
    @Column(name = "median_delay")
    private Integer medianDelay;
    @Column(name = "p90_delay")
    private Integer p90Delay;
    @Column(name = "history_runs")
    private Integer historyRuns;

    public Integer getStationNo() { return stationNo; }
    public String getStationCode() { return stationCode; }
    public Integer getMedianDelay() { return medianDelay; }
    public Integer getP90Delay() { return p90Delay; }
    public Integer getHistoryRuns() { return historyRuns; }
}
