/* FMTY: send a file to the server in small slices.

   A whole PDF can be far bigger than one request may carry, and a phone connection
   cannot be trusted to hold one huge upload open. The server hands back a chunk size
   and tracks the offset; this sends the pieces in order and reports progress.

   window.FMTY_UPLOAD.send(file, {base, csrf}, onProgress) -> Promise<uploadId>
*/
(function () {
  'use strict';

  function post(url, body, csrf) {
    return fetch(url, {
      method: 'POST',
      headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json', Accept: 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify(body)
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) {
          var error = new Error(data.message || 'الرفع ما بدأش. جرّبي تاني.');
          error.code = data.error;
          error.status = response.status;
          throw error;
        }
        return data;
      });
    });
  }

  function put(url, blob, csrf) {
    return fetch(url, {
      method: 'POST',
      headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/octet-stream', Accept: 'application/json' },
      credentials: 'same-origin',
      body: blob
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) {
          var error = new Error(data.message || 'الرفع ما كملش. جرّبي تاني.');
          error.code = data.error;
          error.status = response.status;
          throw error;
        }
        return data;
      });
    });
  }

  function send(file, options, onProgress) {
    var cfg = options || {};
    var base = cfg.base || '';
    var csrf = cfg.csrf || '';
    return post(base + '/lakhli/uploads/', {
      filename: file.name,
      content_type: file.type || '',
      total_bytes: file.size
    }, csrf).then(function (created) {
      var size = created.chunk_size || 2 * 1024 * 1024;
      var id = created.upload_id;
      var sent = 0;
      function next() {
        if (sent >= file.size) return Promise.resolve(id);
        var slice = file.slice(sent, Math.min(sent + size, file.size));
        return put(base + '/lakhli/uploads/' + id + '/chunk/?offset=' + sent, slice, csrf)
          .then(function (data) {
            sent = data.received;
            if (onProgress) onProgress(Math.round(sent / file.size * 100));
            return next();
          });
      }
      return next();
    });
  }

  window.FMTY_UPLOAD = { send: send };
})();
