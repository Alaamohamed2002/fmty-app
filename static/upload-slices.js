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
          error.received = data.received;
          throw error;
        }
        return data;
      });
    });
  }

  /* A slice small enough that a slow phone finishes it well inside the host's
     body-read timeout: a stalled body is cut off by the server, not by us. */
  var SLICE_BYTES = 256 * 1024;
  var SLICE_TRIES = 6;

  function pause(attempt) {
    return new Promise(function (resolve) {
      setTimeout(resolve, Math.min(1000 * attempt, 5000));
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
      var size = Math.min(created.chunk_size || SLICE_BYTES, SLICE_BYTES);
      var id = created.upload_id;
      var sent = 0;

      function report() {
        if (onProgress) onProgress(Math.round(sent / file.size * 100));
      }

      function sendFrom(offset) {
        var slice = file.slice(offset, Math.min(offset + size, file.size));
        return put(base + '/lakhli/uploads/' + id + '/chunk/?offset=' + offset, slice, csrf);
      }

      function next() {
        if (sent >= file.size) return Promise.resolve(id);
        var attempt = 0;

        function tryOnce() {
          return sendFrom(sent).then(function (data) {
            sent = data.received;
            report();
            return next();
          }, function (failure) {
            /* The server may know how many bytes it really holds; continue from there. */
            if (failure && typeof failure.received === 'number' && failure.received > sent && failure.received <= file.size) {
              sent = failure.received;
              report();
              return next();
            }
            var status = failure && failure.status;
            var retryable = !status || status >= 500 || status === 408 || status === 409;
            if (retryable && attempt < SLICE_TRIES) {
              attempt += 1;
              return pause(attempt).then(tryOnce);
            }
            throw failure;
          });
        }

        return tryOnce();
      }
      return next();
    });
  }

  window.FMTY_UPLOAD = { send: send };
})();
