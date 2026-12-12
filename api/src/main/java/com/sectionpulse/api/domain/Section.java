package com.sectionpulse.api.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "dim_section")
public class Section {
    @Id
    @Column(name = "section_id")
    private Long id;
    @Column(name = "from_code")
    private String fromCode;
    @Column(name = "to_code")
    private String toCode;

    public Long getId() { return id; }
    public String getFromCode() { return fromCode; }
    public String getToCode() { return toCode; }
}
