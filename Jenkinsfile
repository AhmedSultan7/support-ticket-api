pipeline {
    agent any

    options {
        timestamps()
        timeout(time: 15, unit: 'MINUTES')
    }

    triggers {
        githubPush()
    }

    environment {
        DB_CONTAINER      = "ci-postgres-${BUILD_NUMBER}"
        TEST_DATABASE_URL = 'postgresql+psycopg://ci_user:ci_only_password@127.0.0.1:55433/tickets_test'
        IMAGE             = 'soltanahmed1960/support-ticket-api'
        TAG               = "${env.GIT_COMMIT.take(7)}"
    }

    stages {
        stage('Check tools') {
            steps {
                sh 'python3.12 --version'
                sh 'docker --version'
            }
        }

        stage('Start test database') {
            steps {
                sh '''
                    docker run -d --rm --name "$DB_CONTAINER" \
                        -e POSTGRES_USER=ci_user \
                        -e POSTGRES_PASSWORD=ci_only_password \
                        -e POSTGRES_DB=tickets_test \
                        -p 127.0.0.1:55433:5432 \
                        postgres:17

                    until docker exec "$DB_CONTAINER" pg_isready -U ci_user -d tickets_test; do
                        sleep 2
                    done
                '''
            }
        }

        stage('Install dependencies') {
            steps {
                sh '''
                    python3.12 -m venv .venv
                    . .venv/bin/activate
                    python -m pip install -r requirements-dev.txt
                '''
            }
        }

        stage('Run tests') {
            steps {
                sh '''
                    . .venv/bin/activate
                    python -m pytest -q --junitxml=report.xml
                '''
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'report.xml'
                }
            }
        }

        stage('Build Docker image') {
            steps {
                sh 'docker build -t $IMAGE:$TAG -t $IMAGE:latest .'
            }
        }

        stage('Push Image') {
            when {
                anyOf {
                    branch 'main'                                   // Multibranch Pipeline
                    expression { env.GIT_BRANCH == 'origin/main' }  // plain Pipeline
                }
            }
            steps {
                withCredentials([usernamePassword(
                    credentialsId: '92d34f85-9897-43b2-84db-b568e707306c',
                    usernameVariable: 'DOCKER_USER',
                    passwordVariable: 'DOCKER_PASS')]) {
                    sh '''
                        echo "$DOCKER_PASS" | docker login -u "$DOCKER_USER" --password-stdin
                        docker push $IMAGE:$TAG
                        docker push $IMAGE:latest
                        docker logout
                    '''
                }
            }
        }
    }

    post {
        always {
            sh 'docker rm -f "$DB_CONTAINER" || true'
        }
    }
}