{{- define "elis.fullname" -}}
{{- .Release.Name | trunc 50 | trimSuffix "-" -}}
{{- end -}}

{{- define "elis.labels" -}}
app.kubernetes.io/name: elis-group
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{- define "elis.selector" -}}
app.kubernetes.io/name: elis-group
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "elis.image" -}}
{{ .Values.image.repository }}:{{ .Values.image.tag }}
{{- end -}}

{{- /* ADDONS and SOURCES of the official image: the add-ons fetched by buildout */ -}}
{{- define "elis.addons" -}}
senaite.lis2a liberia.lis
{{- end -}}

{{- define "elis.sources" -}}
{{- with .Values.addons -}}
senaite.lis2a=git {{ .senaiteLis2a.repository }} rev={{ .senaiteLis2a.rev }},liberia.lis=git {{ .liberiaLis.repository }} rev={{ .liberiaLis.rev }}
{{- end -}}
{{- end -}}

{{- define "elis.zeoAddress" -}}
{{ include "elis.fullname" . }}-zeo:8080
{{- end -}}

{{- /* Zope must know its public address: VirtualHostMonster rewrite */ -}}
{{- define "elis.ingressAnnotations" -}}
nginx.ingress.kubernetes.io/use-regex: "true"
nginx.ingress.kubernetes.io/rewrite-target: /VirtualHostBase/{{ .scheme }}/{{ .host }}:{{ .port }}/VirtualHostRoot/$1
nginx.ingress.kubernetes.io/proxy-body-size: {{ .root.Values.ingress.bodySize | quote }}
nginx.ingress.kubernetes.io/proxy-read-timeout: {{ .root.Values.ingress.timeoutSeconds | quote }}
nginx.ingress.kubernetes.io/proxy-send-timeout: {{ .root.Values.ingress.timeoutSeconds | quote }}
{{- end }}
