FROM alpine:3.20

RUN apk add --no-cache openssh-server bash \
    && addgroup -g 10001 -S alvoice \
    && adduser -u 10001 -S -G alvoice -h /home/alvoice_tunnel -s /sbin/nologin alvoice_tunnel \
    && (passwd -u alvoice_tunnel 2>/dev/null || true) \
    && sed -i 's/^alvoice_tunnel:!:/alvoice_tunnel:*:/' /etc/shadow \
    && mkdir -p /etc/alvoice-ssh /etc/alvoice-hostkeys /run/sshd \
    && chown -R 10001:10001 /etc/alvoice-ssh \
    && chmod 700 /etc/alvoice-ssh

COPY tunnel_entrypoint.sh /usr/local/bin/tunnel_entrypoint.sh
RUN chmod +x /usr/local/bin/tunnel_entrypoint.sh

EXPOSE 2224 19443

ENTRYPOINT ["/usr/local/bin/tunnel_entrypoint.sh"]
