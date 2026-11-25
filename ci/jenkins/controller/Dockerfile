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

# casc.yaml is read straight from the image path (CASC_JENKINS_CONFIG), so every start
# applies the committed configuration, never a copy left in jenkins_home.
COPY --chown=jenkins:jenkins casc.yaml /usr/share/jenkins/ref/casc.yaml
# job-dsl definitions that casc.yaml loads (`jobs:`), read from the image on every start.
# Never under ref/: jenkins.sh copies ref/ into jenkins_home, and a jenkins_home/jobs/ folder
# that exists before start-up makes Jenkins drop the jobs JCasC creates (design §4, found in T4).
COPY --chown=jenkins:jenkins jobs/ /usr/share/jenkins/casc-jobs/

# Resets jenkins_home/plugins on every start, so a persisted newer or removed plugin can't
# outlive its pin; then hands over to the image's own tini + jenkins.sh (see entrypoint.sh).
COPY --chmod=0755 entrypoint.sh /usr/local/bin/senus-controller-entrypoint.sh
ENTRYPOINT ["/usr/local/bin/senus-controller-entrypoint.sh"]
