(function () {
  "use strict";

  var ws = null;
  var username = "";
  var room = "general";
  var dmTarget = null;
  var typingTimer = null;
  var typingSent = false;
  var reconnectDelay = 2000;

  var loginOverlay = document.getElementById("loginOverlay");
  var chatWrap = document.getElementById("chatWrap");
  var usernameInput = document.getElementById("usernameInput");
  var roomSelect = document.getElementById("roomSelect");
  var joinBtn = document.getElementById("joinBtn");
  var loginError = document.getElementById("loginError");
  var messagesEl = document.getElementById("messages");
  var typingEl = document.getElementById("typing");
  var messageInput = document.getElementById("messageInput");
  var sendBtn = document.getElementById("sendBtn");
  var userList = document.getElementById("userList");
  var roomTitle = document.getElementById("roomTitle");
  var chatTitle = document.getElementById("chatTitle");
  var dmBanner = document.getElementById("dmBanner");
  var backToRoom = document.getElementById("backToRoom");

  function wsUrl() {
    var proto = location.protocol === "https:" ? "wss://" : "ws://";
    return proto + location.host + "/ws";
  }

  function connect() {
    ws = new WebSocket(wsUrl());

    ws.onopen = function () {
      reconnectDelay = 2000;
      ws.send(JSON.stringify({ type: "join", username: username, room: room }));
    };

    ws.onmessage = function (event) {
      var msg;
      try {
        msg = JSON.parse(event.data);
      } catch (e) {
        return;
      }
      handle(msg);
    };

    ws.onclose = function () {
      addSystem("Disconnected from server. Reconnecting...");
      setTimeout(connect, reconnectDelay);
      reconnectDelay = Math.min(reconnectDelay * 2, 15000);
    };

    ws.onerror = function () {};
  }

  function send(obj) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(obj));
    }
  }

  function handle(msg) {
    switch (msg.type) {
      case "welcome":
        loginOverlay.classList.add("hidden");
        chatWrap.classList.remove("hidden");
        room = msg.room;
        setRoomTitle();
        messageInput.focus();
        break;
      case "message":
        addMessage(msg);
        break;
      case "system":
        addSystem(msg.text);
        break;
      case "users":
        renderUsers(msg.users || []);
        break;
      case "history":
        messagesEl.innerHTML = "";
        (msg.messages || []).forEach(addMessage);
        addSystem("Loaded " + (msg.messages || []).length + " messages of history for #" + msg.room);
        break;
      case "typing":
        if (msg.username !== username && !dmTarget) {
          showTyping(msg.username + " is typing...");
        }
        break;
      case "dm":
        addDm(msg);
        break;
      case "pong":
        break;
      case "error":
        if (!loginOverlay.classList.contains("hidden")) {
          loginError.textContent = msg.text;
        } else {
          addSystem("Error: " + msg.text);
        }
        break;
    }
  }

  function fmtTime(ts) {
    var d = ts ? new Date(ts * 1000) : new Date();
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function addMessage(msg) {
    if (dmTarget && msg.room) return;
    var el = document.createElement("div");
    el.className = "msg" + (msg.from === username ? " mine" : "") + (msg.bot ? " bot" : "");
    var meta = document.createElement("span");
    meta.className = "meta";
    meta.textContent = msg.from + " · " + fmtTime(msg.time);
    var body = document.createElement("div");
    body.textContent = msg.text;
    el.appendChild(meta);
    el.appendChild(body);
    messagesEl.appendChild(el);
    scrollBottom();
  }

  function addDm(msg) {
    var isMine = msg.from === username;
    var other = isMine ? msg.to : msg.from;
    if (dmTarget && other !== dmTarget) return;
    var el = document.createElement("div");
    el.className = "msg dm" + (isMine ? " mine" : "") + (msg.bot ? " bot" : "");
    var meta = document.createElement("span");
    meta.className = "meta";
    meta.textContent = "DM " + (isMine ? "to " + msg.to : "from " + msg.from) + " · " + fmtTime(msg.time);
    var body = document.createElement("div");
    body.textContent = msg.text;
    el.appendChild(meta);
    el.appendChild(body);
    messagesEl.appendChild(el);
    scrollBottom();
  }

  function addSystem(text) {
    var el = document.createElement("div");
    el.className = "msg system";
    el.textContent = text;
    messagesEl.appendChild(el);
    scrollBottom();
  }

  function scrollBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function showTyping(text) {
    typingEl.textContent = text;
    clearTimeout(showTyping.timer);
    showTyping.timer = setTimeout(function () {
      typingEl.textContent = "";
    }, 2500);
  }

  function renderUsers(users) {
    userList.innerHTML = "";
    users.forEach(function (u) {
      var li = document.createElement("li");
      li.className = "user-row";

      var name = document.createElement("span");
      name.className = "user-name";

      var dot = document.createElement("span");
      dot.className = "dot";
      dot.textContent = "●";
      name.appendChild(dot);
      name.appendChild(document.createTextNode(u + (u === username ? " (you)" : "")));
      li.appendChild(name);

      if (u !== username) {
        var dmButton = document.createElement("button");
        dmButton.type = "button";
        dmButton.className = "btn small dm-button";
        dmButton.textContent = "DM";
        dmButton.title = "Send a private message to " + u;
        dmButton.addEventListener("click", function (event) {
          event.stopPropagation();
          openDm(u);
        });
        li.appendChild(dmButton);
        li.addEventListener("click", function () {
          openDm(u);
        });
      }

      userList.appendChild(li);
    });
  }

  function setRoomTitle() {
    roomTitle.textContent = "# " + room;
    chatTitle.textContent = dmTarget ? "Chat" : "# " + room;
    var btns = document.querySelectorAll(".room-btn");
    btns.forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-room") === room);
    });
  }

  function openDm(user) {
    if (user === username) return;
    dmTarget = user;
    dmBanner.textContent = "Private chat with " + user;
    dmBanner.classList.remove("hidden");
    backToRoom.classList.remove("hidden");
    messagesEl.innerHTML = "";
    addSystem("Private messages with " + user + ". Only you two can see them.");
    messageInput.focus();
  }

  function closeDm() {
    dmTarget = null;
    dmBanner.classList.add("hidden");
    backToRoom.classList.add("hidden");
    messagesEl.innerHTML = "";
    send({ type: "history", room: room });
  }

  function sendMessage() {
    var text = messageInput.value.trim();
    if (!text) return;
    if (dmTarget) {
      send({ type: "dm", to: dmTarget, text: text });
    } else {
      send({ type: "message", text: text });
    }
    messageInput.value = "";
    typingSent = false;
    typingEl.textContent = "";
  }

  joinBtn.addEventListener("click", function () {
    var name = usernameInput.value.trim();
    if (!name) {
      loginError.textContent = "Please enter a username.";
      return;
    }
    username = name;
    room = roomSelect.value;
    loginError.textContent = "";
    connect();
  });

  usernameInput.addEventListener("keydown", function (e) {
    if (e.key === "Enter") joinBtn.click();
  });

  sendBtn.addEventListener("click", sendMessage);

  messageInput.addEventListener("keydown", function (e) {
    if (e.key === "Enter") sendMessage();
  });

  messageInput.addEventListener("input", function () {
    if (!typingSent && messageInput.value.length > 0) {
      typingSent = true;
      send({ type: "typing" });
    }
    clearTimeout(typingTimer);
    typingTimer = setTimeout(function () {
      typingSent = false;
    }, 2500);
  });

  backToRoom.addEventListener("click", closeDm);

  document.querySelectorAll(".room-btn").forEach(function (b) {
    b.addEventListener("click", function () {
      var newRoom = b.getAttribute("data-room");
      if (newRoom === room && !dmTarget) return;
      closeDm();
      room = newRoom;
      setRoomTitle();
      messagesEl.innerHTML = "";
      send({ type: "join", username: username, room: room });
    });
  });
})();
