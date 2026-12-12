package com.sectionpulse.api.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "dim_train")
public class Train {
    @Id
    @Column(name = "train_no")
    private String trainNo;
    @Column(name = "train_name")
    private String name;
    @Column(name = "type_code")
    private String typeCode;
    @Column(name = "n_stops")
    private int stopCount;

    public String getTrainNo() { return trainNo; }
    public String getName() { return name; }
    public String getTypeCode() { return typeCode; }
    public int getStopCount() { return stopCount; }
}
