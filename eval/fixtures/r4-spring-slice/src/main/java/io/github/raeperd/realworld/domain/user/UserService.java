package io.github.raeperd.realworld.domain.user;

public class UserService {
    private final UserRepository userRepository;

    public UserService(UserRepository userRepository) {
        this.userRepository = userRepository;
    }

    public void login() {
        User user = userRepository.findFirstByEmail(null);
        if (user != null) {
            user.matchesPassword("secret");
        }
    }

    public void signUp() {
    }
}
