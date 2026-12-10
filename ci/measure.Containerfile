# The measurement image: the oracle image with strace added from the same dated
# snapshot, for counting system calls only. No oracle verdict and no byte
# comparison runs in it; tools/ratio-syscalls refuses to run anywhere else.
#   podman build --build-arg ORACLE_IMAGE=<the oracle image's id> -f ci/measure.Containerfile ci
ARG ORACLE_IMAGE
FROM ${ORACLE_IMAGE}
# Unlike the oracle image, whose packages are locked inputs installed with no
# network, this fetches strace from the snapshot archive. Every fetch is bounded
# and retried by ci/apt-retry, as tools/pax-posture's is; the install only
# unpacks already fetched archives.
COPY apt-retry /pins/apt-retry
RUN set -e; snapshot=20261024T000000Z; export DEBIAN_FRONTEND=noninteractive; \
  sh /pins/apt-retry 5 timeout --kill-after=30 240 apt-get -o APT::Update::Error-Mode=any update --snapshot "$snapshot"; \
  sh /pins/apt-retry 5 timeout --kill-after=30 900 apt-get --snapshot "$snapshot" install --download-only -y --no-install-recommends strace; \
  apt-get --snapshot "$snapshot" install --no-download -y --no-install-recommends strace; \
  rm -rf /var/lib/apt/lists/* /pins
