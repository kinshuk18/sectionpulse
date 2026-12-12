package com.sectionpulse.api.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "dim_station")
public class Station {
    @Id
    @Column(name = "station_code")
    private String code;
    @Column(name = "station_name")
    private String name;
    @Column(name = "zone_code")
    private String zone;
    private BigDecimal lat;
    private BigDecimal lon;

    public String getCode() { return code; }
    public String getName() { return name; }
    public String getZone() { return zone; }
    public BigDecimal getLat() { return lat; }
    public BigDecimal getLon() { return lon; }
}
