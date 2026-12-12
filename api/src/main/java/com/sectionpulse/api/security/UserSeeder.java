package com.sectionpulse.api.security;

import com.sectionpulse.api.config.AppProperties;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

/** Creates the two accounts from the environment; the environment is the source of truth. */
@Component
public class UserSeeder implements ApplicationRunner {
    private final AppUserRepository users;
    private final PasswordEncoder encoder;
    private final AppProperties props;

    UserSeeder(AppUserRepository users, PasswordEncoder encoder, AppProperties props) {
        this.users = users;
        this.encoder = encoder;
        this.props = props;
    }

    @Override
    public void run(ApplicationArguments args) {
        seed("viewer", props.users().viewerPassword(), "VIEWER");
        seed("controller", props.users().controllerPassword(), "CONTROLLER");
    }

    private void seed(String name, String password, String role) {
        if (password == null || password.length() < 12 || password.startsWith("change-me")) {
            throw new IllegalStateException("Set your own password of 12+ characters for user " + name);
        }
        AppUser user = users.findByUsername(name).orElseGet(() -> new AppUser(name));
        user.update(encoder.encode(password), role);
        users.save(user);
    }
}
