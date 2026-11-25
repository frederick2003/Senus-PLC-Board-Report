# Images stage image (spec 002 design §6.2): the Docker CLI with buildx, to build the api and
# web runtime images on the host's engine through the mounted socket. T2's smoke build proved
# this image under docker-workflow. Its CLI matches the host engine (28.4). It has no bash, so
# `ci/scripts/build-images.sh` is POSIX sh. The tag is exact (NFR-2).
FROM docker:28.4.0-cli

# uid 1000 (the agent's user) has no passwd entry and no writable HOME; the CLI keeps its
# config (buildx state included) under HOME/.docker.
ENV HOME=/tmp

# No entrypoint. docker-workflow starts the container with `cat` and then checks, with
# `docker top`, that `cat` is running. The image's docker-entrypoint.sh is still the running
# process at that moment, so the check fails and the console shows a false "ERROR: The
# container started but didn't run the expected command" (found in T6), although the stage
# runs fine. The stage only runs `sh ci/scripts/build-images.sh`, which doesn't need it.
ENTRYPOINT []
