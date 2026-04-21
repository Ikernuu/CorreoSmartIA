/**
 * Cocinas Rey — Reseñas Google tras Cita
 * ID en n8n: V5NGoA3ofjBx6FVJ
 *
 * Funcionamiento:
 *   - Se ejecuta cada 5 minutos
 *   - Consulta Google Calendar: busca citas que hayan terminado en los últimos 6-8 min
 *   - Si la cita tiene teléfono guardado y aún no se envió reseña → envía WhatsApp
 *
 * Antes de activar, configura en el nodo "Config y Calendarios":
 *   1. reviewLink  → tu enlace de Google Reviews (ej. https://g.page/r/XXXX/review)
 *   2. phoneNumberId → el Phone Number ID de tu Meta WhatsApp Business
 *
 * Credenciales que necesitas en n8n:
 *   - Google Calendar OAuth2 (en el nodo "Listar Eventos GC")
 *   - WhatsApp Business API (en el nodo "Enviar Reseña WhatsApp")
 */

const jsCodeConfig =
  "var now = new Date();\n" +
  "var windowEnd = new Date(now.getTime() - 1 * 60000);\n" +
  "var windowStart = new Date(now.getTime() - 8 * 60000);\n" +
  "// *** CAMBIA ESTOS DOS VALORES ***\n" +
  "var reviewLink = 'https://g.page/r/CAMBIAR_TU_ENLACE/review';\n" +
  "var phoneNumberId = 'CAMBIAR_TU_PHONE_NUMBER_ID';\n" +
  "var calendarios = [\n" +
  "  {key:'susana',name:'Susana',calendarId:'97f49b301d6d95582ccbf23d51f74efee068bed4de031a5c6c3fdb67a7228082@group.calendar.google.com'},\n" +
  "  {key:'pablo',name:'Pablo',calendarId:'feb3b7764c7fb7275e963be955aa776516d82b67c450cf3f55f81880b6cd9858@group.calendar.google.com'},\n" +
  "  {key:'vanesa',name:'Vanesa',calendarId:'3a60ac67ee602e09cc6fd320915c6c673eb032bebcccededacd0f6264c3cf92e@group.calendar.google.com'},\n" +
  "  {key:'isabel',name:'Isabel',calendarId:'c77f5d5736c4c931f1c20bcf36f18e7b437c401492f446aba2773c3571f91157@group.calendar.google.com'},\n" +
  "  {key:'rosi',name:'Rosi',calendarId:'09a5ae30267885e449000d9c1cb93c6a07bf1918910522d53a2147dc50928a8e@group.calendar.google.com'},\n" +
  "  {key:'andrea',name:'Andrea',calendarId:'cc73bbf925f96d784c70106e620d9b8f9e7b6407d2a6bfe853454a8084f37e6b@group.calendar.google.com'},\n" +
  "  {key:'nerea',name:'Nerea',calendarId:'cef6864f7f1a439c9622d1f85e6a6a30612df6ed6bf51b5acd188120d612ea35@group.calendar.google.com'},\n" +
  "  {key:'sara',name:'Sara',calendarId:'bd41c5d7349157622723d461e01f87b38dbcce3258f2b8636ca82941383683b8@group.calendar.google.com'}\n" +
  "];\n" +
  "return calendarios.map(function(cal) {\n" +
  "  return {json: {\n" +
  "    calendarId: cal.calendarId, empleadoNombre: cal.name,\n" +
  "    windowStart: windowStart.toISOString(), windowEnd: windowEnd.toISOString(),\n" +
  "    reviewLink: reviewLink, phoneNumberId: phoneNumberId\n" +
  "  }};\n" +
  "});";

const schedNode = trigger({
  type: 'n8n-nodes-base.scheduleTrigger',
  version: 1.3,
  config: { rule: { interval: [{ field: 'minutes', minutesInterval: 5 }] } }
});

const configNode = node({
  type: 'n8n-nodes-base.code',
  version: 2,
  config: { mode: 'runOnceForAllItems', jsCode: jsCodeConfig }
});

const listarNode = node({
  type: 'n8n-nodes-base.httpRequest',
  version: 4.2,
  config: {
    method: 'GET',
    url: '=https://www.googleapis.com/calendar/v3/calendars/{{ encodeURIComponent($json.calendarId) }}/events',
    authentication: 'predefinedCredentialType',
    nodeCredentialType: 'googleCalendarOAuth2Api',
    sendQuery: true,
    queryParameters: {
      parameters: [
        { name: 'timeMin',      value: '={{ $json.windowStart }}' },
        { name: 'timeMax',      value: '={{ $json.windowEnd }}' },
        { name: 'singleEvents', value: 'true' },
        { name: 'orderBy',      value: 'startTime' }
      ]
    },
    options: {}
  }
});

const setNode = node({
  type: 'n8n-nodes-base.set',
  version: 3.4,
  config: {
    mode: 'raw',
    jsonOutput: "={{ { calendarId: $('Config y Calendarios').item.json.calendarId, reviewLink: $('Config y Calendarios').item.json.reviewLink, phoneNumberId: $('Config y Calendarios').item.json.phoneNumberId } }}",
    includeOtherFields: true,
    include: 'all',
    options: {}
  }
});

const splitNode = node({
  type: 'n8n-nodes-base.splitOut',
  version: 1,
  config: { fieldToSplitOut: 'items', include: 'allOtherFields' }
});

const filterNode = node({
  type: 'n8n-nodes-base.filter',
  version: 2.3,
  config: {
    conditions: {
      conditions: [
        {
          id: 'c1',
          leftValue: "={{ $json.extendedProperties?.private?.telefono }}",
          operator: { type: 'string', operation: 'notEmpty', singleValue: true },
          rightValue: ''
        },
        {
          id: 'c2',
          leftValue: "={{ $json.extendedProperties?.private?.resena_enviada }}",
          operator: { type: 'string', operation: 'notEquals' },
          rightValue: 'true'
        }
      ],
      combinator: 'and',
      options: { caseSensitive: false, typeValidation: 'loose', version: 3 }
    },
    looseTypeValidation: true,
    options: {}
  }
});

const waNode = node({
  type: 'n8n-nodes-base.whatsApp',
  version: 1.1,
  config: {
    resource: 'message',
    operation: 'send',
    phoneNumberId: '={{ $json.phoneNumberId }}',
    recipientPhoneNumber: '={{ $json.extendedProperties.private.telefono }}',
    messageType: 'text',
    textBody: "={{ 'Hola ' + ($json.extendedProperties.private.nombre || 'cliente') + '! Esperamos que hayas quedado muy contento/a con tu visita de ' + ($json.extendedProperties.private.servicio || 'nuestro servicio') + '. Nos ayudaria muchisimo si nos dejaras una resena en Google, solo te lleva un minuto! ' + $json.reviewLink }}"
  }
});

schedNode.to(configNode);
configNode.to(listarNode);
listarNode.to(setNode);
setNode.to(splitNode);
splitNode.to(filterNode);
filterNode.to(waNode);

const wf = workflow({ name: 'Cocinas Rey — Resenas Google tras Cita' })
  .add(schedNode)
  .add(configNode)
  .add(listarNode)
  .add(setNode)
  .add(splitNode)
  .add(filterNode)
  .add(waNode);

export default wf;
