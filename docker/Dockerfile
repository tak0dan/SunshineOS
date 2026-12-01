# The ISO builder: everything make-iso.sh needs, in one container. No Docker socket is used (see docker-shim).
FROM archlinux:latest
RUN pacman-key --init && pacman-key --populate archlinux && \
    pacman -Syu --noconfirm --needed archiso git base-devel sudo rsync python curl zstd jq && pacman -Scc --noconfirm
COPY docker-shim /usr/local/bin/docker
COPY build-iso /usr/local/bin/build-iso
RUN chmod 755 /usr/local/bin/docker /usr/local/bin/build-iso
ENTRYPOINT ["/usr/local/bin/build-iso"]
