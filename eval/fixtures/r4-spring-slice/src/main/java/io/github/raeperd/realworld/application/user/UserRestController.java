package io.github.raeperd.realworld.application.user;

import io.github.raeperd.realworld.domain.user.UserService;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class UserRestController {
    private final UserService userService;

    public UserRestController(UserService userService) {
        this.userService = userService;
    }

    @PostMapping("/users/login")
    public void loginUser() {
        userService.login();
    }

    @PostMapping("/users")
    public void signUp() {
        userService.signUp();
    }
}
