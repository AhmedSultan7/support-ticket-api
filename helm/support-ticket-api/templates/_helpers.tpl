{{- define "stapi.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "stapi.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "stapi.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "stapi.labels" -}}
app.kubernetes.io/name: {{ include "stapi.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{- define "stapi.selectorLabels" -}}
app.kubernetes.io/name: {{ include "stapi.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "stapi.dbSecretName" -}}
{{- if .Values.database.existingSecret -}}
{{- .Values.database.existingSecret -}}
{{- else -}}
{{- printf "%s-db" (include "stapi.fullname" .) -}}
{{- end -}}
{{- end -}}

{{- define "stapi.databaseUrl" -}}
{{- if .Values.postgres.enabled -}}
{{- printf "%s://%s:%s@%s-postgres:5432/%s" .Values.postgres.urlScheme .Values.postgres.auth.username .Values.postgres.auth.password (include "stapi.fullname" .) .Values.postgres.auth.database -}}
{{- else -}}
{{- required "Set database.existingSecret or database.url when postgres.enabled=false" .Values.database.url -}}
{{- end -}}
{{- end -}}
