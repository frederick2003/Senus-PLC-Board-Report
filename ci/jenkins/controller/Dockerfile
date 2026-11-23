# Jenkins controller for spec 002 (design §3–§4): configured entirely as code, nothing in the UI.
# The LTS tag is exact (NFR-2). Update it deliberately, re-resolving plugins.txt against it.
FROM jenkins/jenkins:2.580.2-lts-jdk21

# No setup wizard: security, users and jobs all come from casc.yaml (AC-2).
ENV JAVA_OPTS="-Djenkins.install.runSetupWizard=false" \
    CASC_JENKINS_CONFIG=/usr/share/jenkins/ref/casc.yaml

# Plugins are installed at build time from the fully pinned list, so every rebuild runs the
# same plugin versions (AC-1, AC-3).
COPY --chown=jenkins:jenkins plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt --verbose

COPY --chown=jenkins:jenkins casc.yaml /usr/share/jenkins/ref/casc.yaml
