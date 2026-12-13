package com.sectionpulse.api.domain;

import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;
import java.math.BigDecimal;
import java.sql.Date;
import java.time.LocalDate;
import java.util.List;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

/** Calls into the PL/SQL package pkg_bottleneck. order: share, total or perTrain (sorted in the package). */
@Repository
public class BottleneckDao {
    public record Bottleneck(long sectionId, String fromCode, String toCode, String fromName, String toName,
                             String zone, BigDecimal fromLat, BigDecimal fromLon, BigDecimal toLat,
                             BigDecimal toLon, int days, long observations, double persistence,
                             double meanDelayAdded, Integer cluster, String artefact) {}

    private final EntityManager em;

    BottleneckDao(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public List<Bottleneck> rank(LocalDate from, LocalDate to, int minDays, String zone, int limit, boolean flagged,
                                 String order) {
        StoredProcedureQuery q = em.createStoredProcedureQuery("pkg_bottleneck.rank_sections");
        q.registerStoredProcedureParameter(1, Date.class, ParameterMode.IN);
        q.registerStoredProcedureParameter(2, Date.class, ParameterMode.IN);
        q.registerStoredProcedureParameter(3, Integer.class, ParameterMode.IN);
        q.registerStoredProcedureParameter(4, String.class, ParameterMode.IN);
        q.registerStoredProcedureParameter(5, Integer.class, ParameterMode.IN);
        q.registerStoredProcedureParameter(6, Integer.class, ParameterMode.IN);
        q.registerStoredProcedureParameter(7, void.class, ParameterMode.REF_CURSOR);
        q.registerStoredProcedureParameter(8, String.class, ParameterMode.IN);
        q.setParameter(1, Date.valueOf(from));
        q.setParameter(2, Date.valueOf(to));
        q.setParameter(3, minDays);
        q.setParameter(4, zone);
        q.setParameter(5, limit);
        q.setParameter(6, flagged ? 1 : 0);
        q.setParameter(8, order);
        @SuppressWarnings("unchecked")
        List<Object[]> rows = q.getResultList();
        return rows.stream().map(BottleneckDao::map).toList();
    }

    @Transactional
    public void refresh() {
        em.createStoredProcedureQuery("pkg_bottleneck.refresh_all").execute();
    }

    private static Bottleneck map(Object[] r) {
        return new Bottleneck(num(r[0]).longValue(), (String) r[1], (String) r[2], (String) r[3], (String) r[4],
                (String) r[5], (BigDecimal) r[6], (BigDecimal) r[7], (BigDecimal) r[8], (BigDecimal) r[9],
                num(r[10]).intValue(), num(r[11]).longValue(), num(r[12]).doubleValue(),
                num(r[13]).doubleValue(), r[14] == null ? null : num(r[14]).intValue(), (String) r[15]);
    }

    private static Number num(Object o) {
        return (Number) o;
    }
}
