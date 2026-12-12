/* FMTY لخصلي ↔ Django.

   Real, on the server, for the signed-in account: the summary of pasted text, the
   conversation list, and the saved summaries.
   Not available yet, and said so instead of faked: reading a PDF or photos, and
   asking follow-up questions about a summary.

   The interface expects:
     adapter.summarize(req) -> {title, meta, points:[{k,t}]}
     adapter.followUp(conv, text) -> string
     store.list/get/save/remove over 'chats' and 'saved'
*/
(function () {
  'use strict';
  var cfg = window.FMTY_LAKHASLY_SERVER || {};
  var CSRF = cfg.csrf || '';
  var NUM = ['١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩', '١٠', '١١', '١٢', '١٣', '١٤'];

  function api(path, options) {
    options = options || {};
    var headers = { Accept: 'application/json' };
    if (options.body) {
      headers['Content-Type'] = 'application/json';
      headers['X-CSRFToken'] = CSRF;
    }
    var isForm = typeof FormData !== 'undefined' && options.form instanceof FormData;
    if (isForm) headers['X-CSRFToken'] = CSRF;
    return fetch((cfg.base || '') + path, {
      method: options.method || 'GET',
      headers: headers,
      credentials: 'same-origin',
      body: isForm ? options.form : (options.body ? JSON.stringify(options.body) : undefined)
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) {
          var error = new Error(data.message || 'حصلت مشكلة، جرّبي تاني.');
          error.status = response.status;
          error.code = data.error;
          throw error;
        }
        return data;
      });
    });
  }

  function pointsFromText(text) {
    return String(text || '')
      .split('\n')
      .filter(function (line) { return line.trim(); })
      .map(function (line, index) {
        return { k: NUM[index] || String(index + 1), t: line.replace(/^\s*•\s*/, '').trim() };
      });
  }

  var LENGTH_ASK = { short: 'short', medium: 'medium', long: 'detailed' };
  var LENGTH_SHOW = { short: 'قصير', medium: 'متوسط', detailed: 'مفصّل' };

  function whenLabel(iso) {
    if (!iso) return '';
    var date = new Date(iso);
    var today = new Date();
    var one = 24 * 60 * 60 * 1000;
    var midnight = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
    var day = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
    if (day === midnight) return 'النهارده';
    if (day === midnight - one) return 'امبارح';
    return date.toLocaleDateString('ar-EG', { day: 'numeric', month: 'short' });
  }

  function savedMeta(summary) {
    var bits = [LENGTH_SHOW[summary.length] || 'ملخص', whenLabel(summary.created_at)];
    return bits.filter(Boolean).join(' · ');
  }

  /* the conversation just created by summarize(), so save() can find its summary */
  var lastConversation = null;
  var lastMessage = null;

  function chatFromServer(conversation) {
    return api('/lakhli/conversations/' + conversation.id + '/').then(function (data) {
      var messages = data.conversation.messages.map(function (message) {
        return message.role === 'user'
          ? { r: 'u', t: message.text }
          : { r: 'a', points: pointsFromText(message.text) };
      });
      return {
        id: String(data.conversation.id),
        title: data.conversation.title || 'محادثة',
        when: whenLabel(data.conversation.updated_at),
        count: messages.length,
        msgs: messages
      };
    });
  }

  var adapter = {
    summarize: function (req) {
      var text = (req.text || '').trim();
      var isPdf = req.kind === 'pdf' && req.files && req.files[0];
      if (req.kind === 'images') {
        return Promise.reject(new Error(
          'قراءة الصور لسه مش متوصلة. ارفعي PDF فيه نص، أو الصقي النص دلوقتي.'
        ));
      }
      if (!isPdf && (req.kind !== 'text' || !text)) {
        return Promise.reject(new Error(
          'مفيش حاجة نلخصها. ارفعي PDF فيه نص، أو الصقي نص الدرس.'
        ));
      }
      return api('/lakhli/conversations/', {
        method: 'POST',
        body: { source_kind: isPdf ? 'pdf' : 'text' }
      })
        .then(function (created) {
          lastConversation = created.conversation.id;
          if (isPdf) {
            var form = new FormData();
            form.append('file', req.files[0]);
            form.append('pages', req.mode === 'all' ? '' : (req.pages || []).join(','));
            form.append('length', LENGTH_ASK[req.length] || 'medium');
            return api('/lakhli/conversations/' + lastConversation + '/messages/', {
              method: 'POST',
              form: form
            });
          }
          return api('/lakhli/conversations/' + lastConversation + '/messages/', {
            method: 'POST',
            body: { text: text, length: LENGTH_ASK[req.length] || 'medium' }
          });
        })
        .then(function (answer) {
          lastMessage = answer.reply.id;
          return api('/lakhli/conversations/' + lastConversation + '/');
        })
        .then(function (detail) {
          var reply = detail.conversation.messages[detail.conversation.messages.length - 1];
          var points = pointsFromText(reply.text);
          return {
            title: detail.conversation.title || 'ملخص جديد',
            meta: (isPdf ? 'PDF · ' : 'نص ملصوق · ') + (LENGTH_SHOW[reply.length] || 'متوسط') + ' · ' + points.length + ' نقط',
            points: points
          };
        });
    },

    followUp: function () {
      // A real answer about the capability, not an invented reply about the lesson.
      return Promise.resolve('السؤال على الملخص لسه مش متوصل. تقدر تلخص نص جديد، أو ترجع لملخص محفوظ من «ملخصاتي».');
    }
  };

  var store = {
    list: function (kind) {
      if (kind === 'saved') {
        return api('/lakhli/summaries/').then(function (data) {
          return data.summaries.map(function (summary) {
            return {
              id: String(summary.id),
              title: summary.title,
              meta: savedMeta(summary),
              points: pointsFromText(summary.text)
            };
          });
        });
      }
      return api('/lakhli/conversations/').then(function (data) {
        return Promise.all(data.conversations.slice(0, 20).map(chatFromServer));
      });
    },

    get: function (kind, id) {
      if (kind === 'saved') {
        return api('/lakhli/summaries/' + id + '/').then(function (data) {
          var summary = data.summary;
          return {
            id: String(summary.id),
            title: summary.title,
            meta: savedMeta(summary),
            points: pointsFromText(summary.text)
          };
        });
      }
      return chatFromServer({ id: id });
    },

    save: function (kind, item) {
      if (kind === 'chats') {
        // summarize() already created this conversation on the server
        return Promise.resolve(item);
      }
      if (kind === 'saved') {
        if (!lastMessage) return Promise.reject(new Error('مفيش ملخص نحفظه.'));
        return api('/lakhli/summaries/', {
          method: 'POST',
          body: { message_id: lastMessage, title: item.title }
        }).then(function (data) {
          return {
            id: String(data.summary.id),
            title: data.summary.title,
            meta: savedMeta(data.summary),
            points: pointsFromText(data.summary.text)
          };
        });
      }
      return Promise.resolve(item);
    },

    remove: function (kind, id) {
      if (kind === 'saved') {
        return api('/lakhli/summaries/' + id + '/', { method: 'DELETE' }).then(function () {});
      }
      return Promise.resolve();
    }
  };

  window.FMTY_LAKHASLY_CONFIG = { adapter: adapter, store: store };
})();
