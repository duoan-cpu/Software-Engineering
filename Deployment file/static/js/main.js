// main.js - 全局交互脚本

// 是否自动朗读（默认开启）
let autoSpeak = true;
// 语音合成实例
let synth = window.speechSynthesis;
// 语音列表缓存
let voiceList = [];

// ================= 语音功能初始化 =================
function loadVoices() {
    return new Promise((resolve) => {
        let voices = synth.getVoices();
        if (voices.length > 0) {
            voiceList = voices;
            resolve(voices);
        } else {
            synth.addEventListener('voiceschanged', () => {
                voiceList = synth.getVoices();
                resolve(voiceList);
            }, { once: true });
        }
    });
}

// 切换聊天窗口（防抖优化版，解决双击异常）
let chatToggleTimer = null;
function toggleChat() {
    if (chatToggleTimer) return;
    
    const win = document.getElementById('chatWindow');
    if (!win) return;
    
    // 获取当前显示状态（注意：初始可能是空字符串，应视为隐藏）
    const isHidden = win.style.display === 'none' || win.style.display === '' || getComputedStyle(win).display === 'none';
    
    if (isHidden) {
        win.style.display = 'block';   // 或 'flex'，与 CSS 保持一致
    } else {
        win.style.display = 'none';
    }
    
    // 设置短暂锁，防止快速双击
    chatToggleTimer = setTimeout(() => {
        chatToggleTimer = null;
    }, 200);
}

// 切换自动播报开关
function toggleAutoSpeak() {
    autoSpeak = !autoSpeak;
    const btn = document.getElementById('autoSpeakToggle');
    const icon = btn.querySelector('i');
    if (autoSpeak) {
        icon.className = 'bi bi-volume-up';
        btn.title = '自动播报 (开)';
    } else {
        icon.className = 'bi bi-volume-mute';
        btn.title = '自动播报 (关)';
    }
    btn.classList.toggle('active', autoSpeak);
}

// ================= 语音合成（朗读文本） =================
async function speakText(text, isBot = true) {
    if (!synth) {
        console.warn('浏览器不支持语音合成');
        return;
    }

    if (synth.speaking) {
        synth.cancel();
    }

    if (voiceList.length === 0) {
        await loadVoices();
    }

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'zh-CN';
    utterance.rate = 1.0;
    utterance.pitch = 1.1;
    utterance.volume = 1;

    const chineseVoice = voiceList.find(v => v.lang.includes('zh')) || voiceList.find(v => v.lang.includes('en')) || voiceList[0];
    if (chineseVoice) {
        utterance.voice = chineseVoice;
    }

    utterance.onstart = () => { console.log('语音播报开始:', text.substring(0, 30)); };
    utterance.onend = () => { console.log('语音播报结束'); };
    utterance.onerror = (event) => {
        console.error('语音播报错误:', event.error);
        if (event.error === 'not-allowed') {
            alert('浏览器阻止了自动语音，请先点击页面任意位置激活权限，再重试。');
        }
    };

    synth.speak(utterance);
}

// 停止语音
function stopSpeaking() {
    if (synth && synth.speaking) {
        synth.cancel();
    }
}

// 添加消息到聊天窗口
function addMessage(text, type) {
    const body = document.getElementById('chatBody');
    const div = document.createElement('div');
    div.className = type === 'user' ? 'user-msg' : 'bot-msg';
    div.textContent = text;

    if (type === 'bot') {
        const speakBtn = document.createElement('button');
        speakBtn.className = 'btn btn-sm btn-link text-success p-0 ms-2 speak-btn';
        speakBtn.innerHTML = '<i class="bi bi-volume-up"></i>';
        speakBtn.title = '点击朗读';
        speakBtn.onclick = (e) => {
            e.stopPropagation();
            speakText(text);
        };
        div.appendChild(speakBtn);
    }

    body.appendChild(div);
    body.scrollTop = body.scrollHeight;
    return div;
}

// 发送消息给AI助手
async function sendMessage() {
    const input = document.getElementById('chatInput');
    const msg = input.value.trim();
    if (!msg) return;

    addMessage(msg, 'user');
    input.value = '';

    const body = document.getElementById('chatBody');
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'bot-msg text-muted';
    loadingDiv.id = 'loading_' + Date.now();
    loadingDiv.innerHTML = '<i class="bi bi-three-dots"></i> 碳碳思考中...';
    body.appendChild(loadingDiv);
    body.scrollTop = body.scrollHeight;

    try {
        const resp = await fetch('/api/ai_chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: msg })
        });
        const data = await resp.json();
        document.getElementById(loadingDiv.id)?.remove();

        const reply = data.reply || '碳碳暂时无法回答，请稍后再试。';
        addMessage(reply, 'bot');

        if (autoSpeak) {
            speakText(reply);
        }
    } catch (e) {
        document.getElementById(loadingDiv.id)?.remove();
        const errorMsg = '网络错误，请稍后重试';
        addMessage(errorMsg, 'bot');
        if (autoSpeak) speakText(errorMsg);
    }
}

// 语音输入
function startVoiceInput() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        alert('您的浏览器不支持语音识别，请使用 Chrome 或 Edge。');
        return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = 'zh-CN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    const btn = document.getElementById('voiceInputBtn');
    const icon = btn.querySelector('i');
    const originalIcon = icon.className;
    icon.className = 'bi bi-mic-fill text-danger';
    btn.disabled = true;

    recognition.start();

    recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        document.getElementById('chatInput').value = transcript;
    };

    recognition.onerror = (event) => {
        console.error('语音识别错误:', event.error);
        alert('语音识别失败，请重试');
    };

    recognition.onend = () => {
        icon.className = originalIcon;
        btn.disabled = false;
    };
}

// 初始化语音和欢迎消息朗读按钮
async function initSpeech() {
    await loadVoices();
    console.log('语音列表已加载，共', voiceList.length, '个语音');

    const welcomeDiv = document.getElementById('welcomeMsg');
    if (welcomeDiv) {
        const speakBtn = document.createElement('button');
        speakBtn.className = 'btn btn-sm btn-link text-success p-0 ms-2 speak-btn';
        speakBtn.innerHTML = '<i class="bi bi-volume-up"></i>';
        speakBtn.title = '点击朗读';
        speakBtn.onclick = (e) => {
            e.stopPropagation();
            const text = welcomeDiv.childNodes[0]?.nodeValue?.trim() || '嗨！我是碳碳，有什么关于农业碳汇的问题都可以问我哦~';
            speakText(text);
        };
        welcomeDiv.appendChild(speakBtn);
    }
}

// 页面加载完成
document.addEventListener('DOMContentLoaded', function() {
    // Bootstrap tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (el) { return new bootstrap.Tooltip(el); });

    // 自动调整textarea高度
    document.querySelectorAll('textarea').forEach(ta => {
        ta.style.height = 'auto';
        ta.style.height = ta.scrollHeight + 'px';
    });

    // 初始化语音
    initSpeech();
});

// 图片预览
function previewImage(input) {
    const preview = document.getElementById('imagePreview');
    if (preview && input.files && input.files[0]) {
        const reader = new FileReader();
        reader.onload = e => { preview.src = e.target.result; preview.style.display = 'block'; };
        reader.readAsDataURL(input.files[0]);
    }
}

// 清除签名
function clearSignature() {
    if (typeof signaturePad !== 'undefined') {
        signaturePad.clear();
    }
}