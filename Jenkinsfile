// Placeholder pipeline (spec 002 T4). It only proves the multibranch job, the webhook relay and
// the `Jenkins` check run end to end. T6 replaces it with the gates and image builds (design §6.1).
pipeline {
    agent { label 'docker' }
    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }
    stages {
        stage('Placeholder') {
            steps {
                echo 'Placeholder Jenkinsfile (spec 002 T4). The real pipeline arrives in T6.'
            }
        }
    }
}
