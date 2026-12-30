# Lessons

- A socket path on macOS is limited to 104 characters: tests put the ssh-agent socket in `/tmp`, not in pytest's `tmp_path`.
- An askpass script that calls `kpx secret` unlocks the database for every login: use `kpx run --askpass` for several hosts.
- Test names can carry meaning: the search ranking test needs a site name that also occurs inside another word.
