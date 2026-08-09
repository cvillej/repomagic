package io.github.raeperd.realworld.domain.user;

import org.springframework.data.repository.Repository;

public interface UserRepository extends Repository<User, Long> {
    User findFirstByEmail(Email email);
}
