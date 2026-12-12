package com.sectionpulse.api.security;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "app_user")
public class AppUser {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "user_id")
    private Long id;

    @Column(name = "username")
    private String username;

    @Column(name = "password_hash")
    private String passwordHash;

    @Column(name = "user_role")
    private String role;

    protected AppUser() {}

    public AppUser(String username) {
        this.username = username;
    }

    public String getUsername() { return username; }

    public String getPasswordHash() { return passwordHash; }

    public String getRole() { return role; }

    public void update(String passwordHash, String role) {
        this.passwordHash = passwordHash;
        this.role = role;
    }
}
