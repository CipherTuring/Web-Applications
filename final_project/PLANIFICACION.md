# Planificación del proyecto — Web Applications

**Inspiración:** Rodriguez-Villa et al., *Smartphone Health Assessment for Relapse Prevention (SHARP): a digital solution toward global mental health*, BJPsych Open, 2021. DOI: 10.1192/bjo.2020.142

> Nota: SHARP es un protocolo de estudio y no reporta resultados. De él se toman cuatro ideas:
> - La arquitectura de la solución: app + dashboard + backend.
> - La combinación de datos activos y pasivos.
> - La detección de desviaciones respecto a la línea base personal.
> - La metodología de dos fases: co-diseño + estudio observacional.

> **Versión 2 (reformulada).** Cambios respecto a la versión 1:
> - Acceso restringido a cuentas **@yachaytech.edu.ec**, con un login autónomo que no depende de TI de la universidad.
> - **Verificación del rol profesional** mediante lista blanca + aprobación de un admin.
> - Rediseño del **motor de anomalías**, para que funcione aunque la línea base se forme en un mal estado.

---

## 1. Concepto

**PWA de monitoreo de bienestar con dashboard y detección de desviaciones respecto a la línea base personal, complementada con umbrales clínicos absolutos.**

- **Dominio:** estudiantes universitarios de **Yachay Tech** (estrés, burnout, sueño). Se evita la población clínica y los problemas de ética y de datos reales, pero se conserva el modelo de "detección temprana de recaída".
- **Acceso exclusivo para la comunidad Yachay Tech:** solo se puede entrar con un correo `@yachaytech.edu.ec`. La propiedad del correo se comprueba con un código enviado al buzón, sin integrarse con los sistemas de la universidad.
- **Alcance:** la app no diagnostica ni reemplaza el tratamiento. Emite alertas de tendencia y ofrece contenido de apoyo.

### Qué se adapta de SHARP a web

| SHARP (móvil) | Versión web (PWA) |
|---|---|
| HealthKit / Google Fit, acelerómetro | No disponible en el navegador. El sueño y la actividad se registran por autorreporte, más métricas de interacción |
| GPS pasivo en segundo plano | Geolocation API opcional, solo con la app abierta, convertida en métricas agregadas |
| Smartwatch | Fuera de alcance |
| App nativa + notificaciones | PWA + service worker + Web Push |
| Dashboard clínico | Dashboard web con roles: estudiante, profesional verificado y admin |

---

## 2. Planteamiento del problema, objetivos y justificación

### Problema
- El seguimiento del bienestar depende de autorreportes esporádicos, sin contexto longitudinal ni alerta temprana personalizada.
- Las herramientas existentes suelen ser genéricas, tienen baja retención o son cerradas.

### Objetivo general
Desarrollar una aplicación web que:
- Capture datos de bienestar de forma continua.
- Detecte desviaciones respecto a la línea base de cada usuario y estados de riesgo absolutos.
- Ofrezca apoyo oportuno y visualización para el seguimiento.

### Objetivos específicos
0. Implementar una autenticación autónoma limitada al dominio @yachaytech.edu.ec y un mecanismo de verificación del rol profesional.
1. Implementar check-ins activos: encuesta breve, tamizaje PHQ-9/GAD-7 y mini-juegos cognitivos.
2. Implementar una captura pasiva limitada y respetuosa con la privacidad.
3. Calcular la línea base y detectar anomalías por usuario, de forma robusta ante líneas base formadas en un mal estado.
4. Entregar intervenciones breves (psicoeducación, respiración) al detectar desviaciones y también a demanda.
5. Construir un dashboard para el estudiante y otro para el profesional verificado, con consentimiento explícito.
6. Evaluar la usabilidad y el desempeño del detector.

### Justificación
- **Relevancia:** detectar a tiempo los cambios de conducta permite intervenir antes de que la situación se agrave. El autorreporte aislado pierde esa señal.
- **Utilidad:**
  - Personalización por usuario en lugar de umbrales globales, con una red de seguridad absoluta para quien parte de un mal estado.
  - Bajo costo y acceso desde cualquier dispositivo con navegador.

---

## 3. Módulos del sistema

| Módulo | Descripción | Equivalente en SHARP |
|---|---|---|
| **Autenticación y roles** | Login sin contraseña con un código (OTP) enviado al correo institucional. Validación exacta del dominio `yachaytech.edu.ec`. Roles `student` / `professional` / `admin`. Lista blanca de profesionales y flujo de solicitud y aprobación | — |
| **Tamizaje (intake)** | PHQ-9 y GAD-7 obligatorios al registrarse y al cerrar la calibración (día 14). Luego son semanales y opcionales | Surveys |
| **Check-in activo** | Encuesta de 2–3 min sobre ánimo, ansiedad, sueño, interacción social y estrés. Es diaria durante el primer mes y luego 2 veces por semana | Surveys de mindLAMP |
| **Mini-juegos cognitivos** | Tipo Trail Making y tiempo de reacción (JS/Canvas). Se ofrecen tras la encuesta y a demanda | Cognitive tests |
| **Captura pasiva** | Hora y duración de uso, regularidad de check-ins, sueño ingresado. Geolocalización opcional convertida en distancia y lugares únicos, sin guardar coordenadas | Passive data |
| **Motor de anomalías** | Detector de nivel (absoluto), detector de cambio (z-score robusto con calidad de la línea base) y detector de tendencia. Las señales de crisis se atienden de inmediato | Anomaly detection |
| **Intervenciones** | Tarjetas de psicoeducación (sueño, actividad, social, mindfulness) y ejercicio de respiración. Se disparan por alertas o a demanda | Psychoeducation |
| **Dashboards** | Vista del estudiante (tendencias, historial), vista del profesional verificado (estudiantes que consintieron, alertas) y panel admin (lista blanca, solicitudes, auditoría) | Dashboard |
| **Privacidad y consentimiento** | La identidad (email) se guarda separada de los datos, que llevan seudónimo. Cifrado en tránsito, sin coordenadas crudas y opt-out por sensor sin afectar el uso general | Privacy by design |

---

## 4. Arquitectura y stack

*(Ajustar a lo que exija el curso.)*

```
[PWA cliente]  <--HTTPS + cookie httpOnly (JWT)-->  [API REST FastAPI]  <-->  [PostgreSQL]
 - UI + gráficos                                     - auth OTP y roles          - users, identities, otp_codes
 - service worker                                    - ingesta de datos          - professional_allowlist/requests
 - Web Push                                          - motor de anomalías        - checkins, intake_screenings
 - juegos (Canvas)                                   - scheduler                 - cognitive_results, passive_metrics
                                                            |                    - baselines, normative_reference
                                                            v                    - alerts, interventions, audit_log
                                                    [SMTP propio / Mailpit]
```

- **Frontend:** HTML/CSS/JS (o React/Vue), service worker, Chart.js o D3.
- **Backend:**
  - FastAPI, porque Python facilita el análisis.
  - JWT propio en una cookie httpOnly, con roles.
  - APScheduler o cron para los recordatorios y el recálculo de líneas base.
- **BD:** PostgreSQL.
- **Correo:**
  - Desarrollo: **Mailpit** dentro de Docker Compose (bandeja web en `localhost:8025`).
  - Demo o producción: SMTP propio del equipo, como Gmail con contraseña de aplicación o el plan gratuito de Brevo/Resend.
- **Despliegue:** Docker Compose. Un solo comando levanta todo, lo que se necesita para las instrucciones de ejecución.

### 4.1 Autenticación (autónoma, sin depender de TI)

No se usa SSO (Microsoft Entra ID o Google Workspace) porque exigiría registrar la app en el tenant de la universidad. En su lugar se usa **OTP por correo**: si el usuario recibe el código en su buzón `@yachaytech.edu.ec`, demuestra que lo controla.

```
[PWA] email  -> POST /auth/otp/request -> valida dominio -> genera código -> SMTP -> buzón @yachaytech
[PWA] código -> POST /auth/otp/verify  -> verifica      -> crea/carga usuario -> resuelve rol -> cookie httpOnly (JWT)
```

- **Validación del dominio (en el backend):**
  - Normalizar el email (trim, minúsculas).
  - Separarlo en `local@domain` y exigir `domain == "yachaytech.edu.ec"` exacto.
  - No usar `endswith` sobre el texto completo, porque aceptaría `evilyachaytech.edu.ec`.
  - Rechazar subdominios y emails mal formados.
- **Código OTP:**
  - 6 dígitos, válido 10 minutos y de un solo uso.
  - Se guarda con hash, nunca en claro.
  - Máximo 5 intentos por código.
  - Límite de peticiones por email y por IP.
  - Respuesta genérica, para no revelar si un correo ya está registrado.
- **Sesión:**
  - JWT propio en una cookie httpOnly, Secure y SameSite=Lax, con expiración corta y refresh.
  - El rol se resuelve siempre en el servidor (BD), nunca desde el frontend.
- **Configuración** por variables de entorno: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `MAIL_FROM`, `ADMIN_EMAILS`, `JWT_SECRET`.
- **Riesgo conocido:** el filtro de Outlook puede mandar el código a "Correo no deseado". La UI avisa que hay que revisar esa carpeta.
- **Modo desarrollo:** el "dev login" falso solo existe con `ENV=development` y se rechaza en producción.

### 4.2 Verificación de profesionales

1. **Nadie elige su rol.** Todo login nuevo con dominio válido se crea como `student`.
2. **Lista blanca:** si el email está en `professional_allowlist` (activo), el usuario queda como `professional` al verificar su código. La lista la carga el admin.
3. **Solicitud:** quien no esté en la lista puede pedir el rol desde su perfil con su número de registro SENESCYT, su cargo y su unidad.
   - La solicitud queda `pending` y, mientras tanto, la persona no tiene acceso a datos de estudiantes.
   - El admin comprueba el título en la consulta pública de SENESCYT y después aprueba o rechaza dando un motivo.
4. **Admin inicial:** se define por la variable `ADMIN_EMAILS` (el equipo del proyecto, con correos del dominio). Los admins no se crean desde la UI.
5. **Revocación:** el admin puede revocar el rol o desactivar una entrada de la lista blanca. Como el rol se comprueba en la BD, el cambio se aplica en la siguiente petición. Todo queda en `audit_log`.
6. **Consentimiento:** aunque esté verificado, un profesional solo ve a los estudiantes que **le dieron consentimiento**, y por defecto los ve con seudónimo.

### Modelo de datos (borrador)

**Identidad y acceso**
- `users(id, pseudonym_id, role[student|professional|admin], status, created_at)`
- `identities(user_id, email, email_verified_at, last_login)`: la identidad va separada de los datos de bienestar.
- `otp_codes(id, email, code_hash, expires_at, attempts, used_at)`
- `professional_allowlist(email, cargo, unidad, added_by, added_at, active)`
- `professional_requests(id, user_id, senescyt_registro, cargo, unidad, justificacion, status[pending|approved|rejected], reviewed_by, reviewed_at, motivo)`
- `consents(user_id, sensor_or_professional, granted, updated_at)`
- `audit_log(id, actor_id, action, target, ts, detail)`

**Datos de bienestar**
- `intake_screenings(id, user_id, ts, phq9, phq9_item9, gad7, phase[intake|fin_calibracion|seguimiento])`
- `checkins(id, user_id, ts, mood, anxiety, sleep_hours, social, stress)`
- `cognitive_results(id, user_id, ts, game, rt_mean, errors, duration)`
- `passive_metrics(id, user_id, date, distance_km?, unique_places?, session_count, session_minutes, checkin_regularity)`

**Motor e intervenciones**
- `baselines(user_id, metric, kind[movil|referencia], median, mad, window_days, quality[confiable|comprometida|insuficiente], w_personal, calibrated_at, updated_at)`
- `normative_reference(metric, median, mad, source)`
- `alerts(id, user_id, ts, detector[nivel|cambio|tendencia|crisis], score, metrics_triggered, status)`
- `interventions(id, alert_id?, user_id, type, shown_at, completed)`

### Endpoints principales (borrador)

**Autenticación**
- `POST /auth/otp/request`, `POST /auth/otp/verify`
- `GET /auth/me`, `POST /auth/logout`

**Rol profesional**
- `POST /professional-requests`, `GET /professional-requests/me`

**Admin**
- `GET /admin/professional-requests`
- `POST /admin/professional-requests/{id}/approve`, `POST /admin/professional-requests/{id}/reject`
- `GET|POST|DELETE /admin/allowlist`
- `POST /admin/users/{id}/revoke-professional`
- `GET /admin/audit`

**Datos**
- `POST /intake`
- `POST /checkins`, `GET /checkins`
- `POST /cognitive`, `POST /passive`

**Dashboards**
- `GET /dashboard/me`
- `GET /dashboard/patients`: exige `role=professional` y el consentimiento de cada estudiante.

**Otros**
- `GET /alerts`, `POST /consents`
- `GET /interventions`

---

## 5. Motor de anomalías

**Problema a resolver:** una línea base puramente personal falla en dos casos:
- **El estudiante forma su línea base en un mal estado** (deprimido, ansioso, sin dormir). Su "normal" sería ese estado y nunca habría desviación que alertar.
- **El deterioro es gradual.** La ventana móvil lo va absorbiendo.

Por eso el motor combina detectores y protege la línea base.

1. **Tamizaje inicial (intake):**
   - PHQ-9 y GAD-7 son obligatorios al registrarse y se repiten al cerrar la calibración (día 14).
   - Así se sabe en qué estado se forma la línea base.
2. **Detector de NIVEL (absoluto),** activo desde el día 1, también durante la calibración:
   - Usa umbrales fijos de escalas validadas: PHQ-9 ≥ 10 (moderado; Kroenke et al., 2001) y GAD-7 ≥ 10 (Spitzer et al., 2006).
   - También alerta con ánimo o estrés en el extremo de la escala (p. ej. ≤ 2/10) o con sueño < 5 h durante N días seguidos.
   - Los umbrales van en configuración.
3. **Detector de CAMBIO (personal):**
   - Línea base móvil (14–28 días) por usuario y métrica, con mediana y MAD.
   - `z = 0.6745 · (x − mediana) / MAD`.
   - El score compuesto es una combinación ponderada de |z|. La alerta salta si supera el umbral durante N días consecutivos.
4. **Calidad de la línea base,** clasificada al cerrar la calibración:
   - **`confiable`:** el intake y el cierre están bajo los umbrales clínicos y la mediana está dentro del rango normativo. Se usa el z-score personal tal cual.
   - **`comprometida`:** el intake o la mediana caen en el rango de riesgo.
     - No se toma como referencia "sana". El detector de cambio usa una **referencia híbrida**: `ref = w·personal + (1−w)·normativa`, con `w` bajo (p. ej. 0.3). Es un shrinkage hacia valores de estudiantes sanos, tomados de `normative_reference` (literatura o piloto). Así, quedarse en el mismo estado malo sigue contando como desviación.
     - Desde el inicio se muestran recursos de apoyo y la sugerencia de acudir a Bienestar Estudiantil.
     - Se recalibra automáticamente cuando el estudiante encadena X semanas bajo los umbrales.
   - **`insuficiente`:** hubo menos de N check-ins en la calibración. Se extiende la calibración y mientras tanto solo funciona el detector de nivel.
5. **Protección contra la deriva:**
   - **Actualización asimétrica:** los días marcados como anómalos o que superan el umbral de nivel **no entran** en la ventana de la línea base. Las mejoras sí entran.
   - **Línea base de referencia congelada:** además de la móvil, se guarda la mejor ventana "confiable" histórica. El detector de cambio compara contra ambas y usa la peor desviación.
   - **Detector de TENDENCIA:**
     - Calcula la pendiente robusta (Theil-Sen) de las últimas 3–4 semanas.
     - Una pendiente negativa sostenida alerta aunque ningún día por separado sea anómalo.
6. **Señales de crisis sin espera:**
   - Si el ítem 9 del PHQ-9 (ideación suicida) es > 0, se muestran de inmediato los recursos de crisis con números verificados. No se espera a la línea base ni a días consecutivos.
   - Si el estudiante dio consentimiento, también se avisa al profesional vinculado.
7. **Combinación:**
   - La alerta se dispara con `nivel OR cambio OR tendencia`.
   - Se guarda qué detector la disparó (`alerts.detector`), lo que sirve para elegir la intervención y para la evaluación.
8. **Intervención:** cada métrica desviada se asocia a una tarjeta. Por ejemplo, baja movilidad lleva a la tarjeta de actividad y sueño reducido a la de higiene del sueño.
9. **Extensión opcional:** Isolation Forest por usuario.
10. **Comparación (como en SHARP):** contra un predictor ingenuo (la media del usuario) y contra el z-score puro sin las protecciones anteriores.

---

## 6. Metodología (prototipado iterativo, dos fases)

| Fase | Semanas | Actividad |
|---|---|---|
| **1. Co-diseño** | 1–3 | Prototipo (Figma/HTML). Entre 5 y 8 estudiantes dan feedback sobre funciones y visualizaciones, y eso se traduce a una especificación técnica |
| **Desarrollo** | 3–7 | MVP en iteraciones cortas, con pruebas de usuario en cada iteración |
| **2. Piloto observacional** | 7–9 | Entre 10 y 15 voluntarios usan la app 2 semanas con consentimiento informado. En paralelo, se generan datos sintéticos con anomalías inyectadas para validar el detector (ver §8) |
| **Evaluación y cierre** | 9–10 | SUS, precisión y recall del detector, documentación y repositorio |

*(Cronograma relativo; ajustar a la fecha de entrega real.)*

---

## 7. Alcance

### MVP (obligatorio)
- [ ] Login OTP al correo institucional con validación exacta del dominio
- [ ] Roles (`student` / `professional` / `admin`), lista blanca de profesionales, `ADMIN_EMAILS` y panel admin mínimo
- [ ] Intake PHQ-9/GAD-7 (registro y fin de calibración) y manejo inmediato del ítem 9
- [ ] Check-in activo
- [ ] Un juego cognitivo
- [ ] Motor de anomalías:
  - [ ] Detector de nivel
  - [ ] Z-score robusto con calidad de la línea base y referencia híbrida
  - [ ] Actualización asimétrica
- [ ] Alertas con tarjeta de psicoeducación
- [ ] Dashboard del estudiante
- [ ] Docker Compose (con Mailpit) + README de ejecución

### Segunda prioridad
- [ ] Dashboard de profesional con permisos por consentimiento
- [ ] Flujo de solicitud y aprobación de profesionales (SENESCYT) y auditoría visible para el admin
- [ ] Detector de tendencia (Theil-Sen) y línea base de referencia congelada
- [ ] Métricas pasivas (uso, geolocalización agregada)
- [ ] Notificaciones push (PWA)

### Opcional
- [ ] Isolation Forest por usuario
- [ ] Multilenguaje (ES/EN)
- [ ] Exportación de datos del usuario

---

## 8. Evaluación

- **Usabilidad:** System Usability Scale (SUS) con los participantes del piloto.
- **Detector:** precisión, recall y F1 sobre datos sintéticos con anomalías inyectadas, por detector y combinados. Se compara contra el z-score puro y contra el predictor ingenuo (la media). El benchmark incluye estos escenarios:
  - (a) Usuario sano con una caída brusca.
  - (b) Usuario que **arranca en estado depresivo** y se mantiene igual. El detector de nivel y la referencia híbrida deben alertar; el z-score puro no, lo que demuestra el problema.
  - (c) Deterioro gradual a lo largo de 4 semanas. Los detectores de tendencia y de base congelada deben alertar.
  - (d) Usuario que arranca mal y mejora. Se debe recalibrar sin generar falsas alarmas.
- **Engagement:** tasa de check-ins completados y retención durante el piloto.

---

## 9. Trabajos relacionados (punto de partida)

- LAMP / mindLAMP (plataforma open source de SHARP): Torous et al., JMIR Ment Health, 2016.
- CrossCheck: Ben-Zeev et al., Psychiatr Rehabil J, 2017.
- Barnett et al., *Relapse prediction in schizophrenia through digital phenotyping: a pilot study*, Neuropsychopharmacology, 2018.
- Wisniewski, Henson, Torous, Front Psychiatry, 2019.
- Baumel et al., engagement con apps de salud mental, J Med Internet Res, 2019.
- Yardley et al., *person-based approach*, J Med Internet Res, 2015.
- Kroenke, Spitzer, Williams, *The PHQ-9*, J Gen Intern Med, 2001 (umbrales del detector de nivel).
- Spitzer et al., *A brief measure for assessing generalized anxiety disorder: the GAD-7*, Arch Intern Med, 2006.
- **Pendiente:**
  - Buscar trabajos recientes (2022 en adelante) sobre digital phenotyping en web/PWA y detección de anomalías en bienestar.
  - Buscar valores normativos de PHQ-9/GAD-7 en estudiantes universitarios, idealmente de Ecuador o Latinoamérica.

---

## 10. Consideraciones éticas y de seguridad

**Ética**
- Aclarar en la app que no diagnostica ni reemplaza la atención profesional.
- Pantalla de recursos de crisis con números locales verificados, mostrada de inmediato si el ítem 9 del PHQ-9 es > 0.
- Consentimiento informado para el piloto; participación voluntaria.

**Privacidad**
- La identidad (email) se guarda separada de los datos de bienestar, que se muestran con seudónimo.
- No se almacenan coordenadas crudas.
- Cifrado en tránsito.
- Opt-out por sensor.
- Los datos del piloto se anonimizan.

**Seguridad**
- Mínimo privilegio por rol. El rol se resuelve siempre en el servidor.
- `audit_log` registra los cambios de rol y cada acceso de un profesional a los datos de un estudiante.
- Los códigos OTP se guardan con hash y tienen expiración, un solo uso y límite de intentos. El login tiene límite de peticiones.
- Cookies httpOnly, Secure y SameSite. Protección CSRF.
- Las credenciales SMTP y los secretos JWT van solo en `.env`, que no se sube al repo.

---

## 11. Decisiones pendientes

- [ ] Stack exigido por el curso
- [ ] Tamaño del equipo
- [ ] Fecha de entrega
- [x] Dominio final: estudiantes de Yachay Tech (`@yachaytech.edu.ec`)
- [x] Método de login: OTP por correo, autónomo y sin depender de TI
- [x] Verificación de profesionales: lista blanca + aprobación del admin (SENESCYT)
- [ ] Proveedor SMTP para la demo: Gmail del equipo con contraseña de aplicación, o Brevo/Resend
- [ ] Quiénes van en `ADMIN_EMAILS`
- [ ] Lista inicial de profesionales para la demo (pueden ser correos del equipo haciendo de profesionales)
- [ ] Valores normativos para `normative_reference` y parámetros del motor (`w`, N días, X semanas para recalibrar)
