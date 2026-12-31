// The window where a visitor of the public city signs in: nickname, e-mail and password, or Google.
// It is part of the page, not of the game, so that password managers and Google's button work.
// The game calls pede(nick) and falhou(text), and reads `text`: the start of the conversation, as JSON.
(() => {
	const CITIES = ['Porto Aurora', 'Monte Sereno'];
	let city = 0;
	// Each city has its own accounts, so each keeps its own nickname and session.
	let NAME = 'porto-aurora-conta';        // nickname that entered here last
	let KEY = 'porto-aurora-chave';         // session of this browser
	const CLIENT = window.ECO_GOOGLE || '';
	const random = () => [...crypto.getRandomValues(new Uint8Array(24))].map((b) => b.toString(16).padStart(2, '0')).join('');
	const read = (box, k) => { try { return box.getItem(k) || ''; } catch { return ''; } };
	const write = (box, k, v) => { try { if (v) box.setItem(k, v); else box.removeItem(k); } catch { /* private window */ } };
	let mode = 'entrar';
	let token = '';
	let box = null;
	let sent = null;

	const css = `
#eco-conta { border: 0; border-radius: 26px; padding: 30px 32px 24px; width: min(420px, calc(100vw - 32px)); box-sizing: border-box; background: #0b2927; color: #fffdf1; font: 16px/1.4 system-ui, 'Segoe UI', sans-serif; max-height: calc(100dvh - 24px); overflow: auto; touch-action: auto; }
#eco-conta::backdrop { background: #061d21b3; }
#eco-conta h2 { margin: 0 40px 4px 0; font-size: 26px; line-height: 1.2; }
#eco-conta p { margin: 0 0 16px; color: #b9d3c7; font-size: 14px; }
#eco-conta label { display: block; margin: 0 0 12px; font-size: 14px; color: #b9d3c7; }
#eco-conta input:not([type=checkbox]) { display: block; width: 100%; box-sizing: border-box; margin-top: 5px; padding: 12px 14px; border: 2px solid transparent; border-radius: 12px; background: #254642; color: #fffdf1; font: inherit; }
#eco-conta input:focus-visible, #eco-conta button:focus-visible { outline: none; border-color: #caf76d; }
#eco-conta label.linha { display: flex; gap: 9px; align-items: center; }
#eco-conta label.linha input { width: 18px; height: 18px; accent-color: #caf76d; margin: 0; }
#eco-conta button { border: 2px solid transparent; border-radius: 12px; padding: 11px 14px; font: 600 16px system-ui, 'Segoe UI', sans-serif; cursor: pointer; background: #173f3a; color: #fffdf1; }
#eco-conta button.forte { width: 100%; background: #caf76d; color: #102e2b; }
#eco-conta button.solto { background: none; color: #caf76d; padding: 8px 4px; font-size: 14px; }
#eco-conta button:disabled { opacity: .6; cursor: default; }
#eco-conta .fecha { position: absolute; right: 18px; top: 18px; width: 44px; height: 44px; padding: 0; font-size: 22px; background: none; }
#eco-conta .fim { display: flex; justify-content: space-between; flex-wrap: wrap; margin-top: 8px; }
#eco-conta .erro { color: #ffd070; min-height: 0; margin: 0 0 12px; }
#eco-conta .erro:empty { display: none; }
#eco-conta .ou { display: flex; align-items: center; gap: 12px; margin: 16px 0; color: #b9d3c7; font-size: 14px; }
#eco-conta .ou::before, #eco-conta .ou::after { content: ''; flex: 1; height: 1px; background: #315f56; }
#eco-conta .google { display: flex; justify-content: center; min-height: 44px; color-scheme: light; }
#eco-conta small { display: block; margin-top: 12px; color: #b9d3c7; font-size: 13px; }
#eco-conta [hidden] { display: none !important; }`;

	const TEXT = {
		volta: ['Que bom ver você', 'Sua conta está guardada neste navegador.', 'Continuar'],
		entrar: ['Entrar na cidade', 'Use o seu apelido ou e-mail.', 'Entrar'],
		criar: ['Criar conta', 'É de graça. Use um apelido, nunca o seu nome verdadeiro.', 'Criar conta'],
		codigo: ['Nova senha', 'Use o código que você gerou no celular do jogo (Perfil) ou peça um a quem cuida da cidade.', 'Trocar a senha'],
		novo: ['Falta o apelido', 'O Google confirmou você. Escolha como vai se chamar na cidade.', 'Criar conta'],
		liga: ['Ligar ao Google', 'Digite a senha da conta que já existe. Depois você entra pelas duas formas.', 'Ligar e entrar'],
	};
	const SHOWN = {
		volta: [], entrar: ['who', 'pass', 'keep'], criar: ['nick', 'mail', 'pass', 'keep'],
		codigo: ['who', 'code', 'pass', 'keep'], novo: ['nick', 'keep'], liga: ['who', 'pass', 'keep'],
	};

	function build() {
		const style = document.createElement('style');
		style.textContent = css;
		document.head.append(style);
		box = document.createElement('dialog');
		box.id = 'eco-conta';
		box.setAttribute('aria-labelledby', 'eco-titulo');
		box.innerHTML = `
<form method="dialog" novalidate>
	<button type="button" class="fecha" aria-label="Fechar">×</button>
	<h2 id="eco-titulo"></h2><p class="sobre"></p>
	<p class="erro" role="alert"></p>
	<label data-f="nick">Apelido no jogo<input name="nick" maxlength="22" autocomplete="nickname"></label>
	<label data-f="mail">E-mail<input name="mail" type="email" maxlength="200" autocomplete="email"></label>
	<label data-f="who">Apelido ou e-mail<input name="who" maxlength="200" autocomplete="username"></label>
	<label data-f="code">Código da conta<input name="code" maxlength="40" autocomplete="one-time-code"></label>
	<label data-f="pass"><span class="qual">Senha</span><input name="pass" type="password" maxlength="72"></label>
	<label data-f="keep" class="linha"><input name="keep" type="checkbox" checked>Lembrar neste navegador</label>
	<button class="forte" type="submit"></button>
	<div class="fim">
		<button type="button" class="solto" data-ir="criar">Criar conta</button>
		<button type="button" class="solto" data-ir="entrar">Já tenho conta</button>
		<button type="button" class="solto" data-ir="codigo">Esqueci a senha</button>
		<button type="button" class="solto" data-ir="liga">Já tenho conta com senha</button>
		<button type="button" class="solto" data-ir="outra">Usar outra conta</button>
	</div>
	<div class="com"><div class="ou">ou</div><div class="google"></div></div>
	<small></small>
</form>`;
		document.body.append(box);
		box.querySelector('.fecha').onclick = () => box.close();
		box.querySelectorAll('[data-ir]').forEach((b) => {
			b.onclick = () => {
				if (b.dataset.ir === 'outra') { write(localStorage, NAME, ''); write(localStorage, KEY, ''); write(sessionStorage, KEY, ''); show('entrar'); } else show(b.dataset.ir);
			};
		});
		box.querySelector('form').onsubmit = (e) => { e.preventDefault(); submit(); };
		// The game listens to the whole page: what is typed here stays here.
		for (const kind of ['keydown', 'keyup', 'keypress']) box.addEventListener(kind, (e) => e.stopPropagation());
	}

	function google() {
		const place = box.querySelector('.google');
		if (!CLIENT || place.dataset.on) return;
		place.dataset.on = '1';
		const s = document.createElement('script');
		s.src = 'https://accounts.google.com/gsi/client';
		s.onload = () => {
			window.google.accounts.id.initialize({ client_id: CLIENT, auto_select: false, callback: (r) => { token = r.credential; go({ how: 'google', token }); } });
			window.google.accounts.id.renderButton(place, { theme: 'outline', size: 'large', shape: 'pill', text: 'continue_with', locale: 'pt-BR', width: 300 });
		};
		s.onerror = () => { delete place.dataset.on; s.remove(); place.textContent = 'O Google não respondeu. Use o e-mail e a senha.'; };
		document.head.append(s);
	}

	const field = (name) => box.querySelector(`[name=${name}]`);
	function show(next, error = '') {
		mode = next;
		const [title, about, button] = TEXT[mode];
		const last = read(localStorage, NAME);
		box.querySelector('h2').textContent = mode === 'entrar' ? `Entrar em ${CITIES[city]}` : title;
		box.querySelector('.sobre').textContent = mode === 'entrar' || mode === 'criar' ? `Cidade: ${CITIES[city]}. ${about}` : about;
		box.querySelector('.erro').textContent = error;
		box.querySelector('.forte').textContent = mode === 'volta' ? `Continuar como ${last}` : button;
		box.querySelector('.forte').disabled = false;
		box.querySelectorAll('[data-f]').forEach((l) => { l.hidden = !SHOWN[mode].includes(l.dataset.f); });
		const links = { volta: ['outra'], entrar: ['criar', 'codigo'], criar: ['entrar'], codigo: ['entrar'], novo: ['liga'], liga: ['entrar'] }[mode];
		box.querySelectorAll('[data-ir]').forEach((b) => { b.hidden = !links.includes(b.dataset.ir); });
		box.querySelector('.com').hidden = !CLIENT || !['entrar', 'criar'].includes(mode);
		box.querySelector('.qual').textContent = mode === 'codigo' ? 'Nova senha (8 letras ou mais)' : mode === 'criar' ? 'Senha (8 letras ou mais)' : 'Senha';
		field('pass').autocomplete = mode === 'criar' || mode === 'codigo' ? 'new-password' : 'current-password';
		box.querySelector('small').textContent = mode === 'criar' || mode === 'novo' ? 'O e-mail é guardado de forma cifrada e nunca aparece para ninguém. Se você tem menos de 18 anos, crie a conta com um responsável.' : '';
		google();
		if (!box.open) box.showModal();
		const first = SHOWN[mode].filter((n) => n !== 'keep').map(field).find((i) => !i.value) || box.querySelector('.forte');
		first.focus();
	}

	function submit() {
		const v = (n) => field(n).value.trim();
		if (mode === 'volta') { go(null); return; }
		const empty = SHOWN[mode].filter((n) => n !== 'keep').find((n) => !field(n).value.trim());
		if (empty) { show(mode, 'Preencha todos os campos.'); field(empty).focus(); return; }
		const pass = field('pass').value;
		if (mode === 'entrar') go({ how: 'entrar', who: v('who'), pass });
		if (mode === 'criar') go({ how: 'criar', nick: v('nick'), mail: v('mail'), pass });
		if (mode === 'codigo') go({ how: 'codigo', who: v('who'), code: v('code'), pass });
		if (mode === 'novo') go({ how: 'google', token, nick: v('nick') });
		if (mode === 'liga') go({ how: 'google', token, who: v('who'), pass });
	}

	function go(auth) {
		const keep = field('keep').checked;
		let key = (auth && read(sessionStorage, KEY)) || read(localStorage, KEY);
		if (key.length !== 48) key = random();
		sent = { key, keep, auth };
		box.querySelector('.erro').textContent = '';
		box.querySelector('.forte').disabled = true;
		// On a first visit the game waits for the graphics of the streets (streets_done in main.gd).
		const tell = () => {
			if (!sent) return;
			const ready = window.ECO_RUAS || window.ECO_PRONTO;
			box.querySelector('.forte').textContent = ready ? 'Entrando…' : 'Preparando as ruas da cidade…';
			if (!ready) setTimeout(tell, 300);
		};
		tell();
		window.ECO_CONTA.text = JSON.stringify({ name: read(localStorage, NAME), key, ...(auth ? { auth } : {}) });
	}

	window.ECO_CONTA = {
		text: '',
		pede(nick, chosen) {
			city = chosen === 1 ? 1 : 0;
			NAME = 'porto-aurora-conta' + (city ? '-2' : '');
			KEY = 'porto-aurora-chave' + (city ? '-2' : '');
			if (!box) build();
			if (nick && !field('nick').value) field('nick').value = nick;
			const last = read(localStorage, NAME);
			show(last && read(localStorage, KEY) ? 'volta' : mode === 'volta' ? 'entrar' : mode);
		},
		// The city answered with the nickname: the browser may keep the session.
		entrou(nick) {
			if (!sent) return;
			if (sent.auth) {
				write(localStorage, NAME, sent.keep ? nick : '');
				write(localStorage, KEY, sent.keep ? sent.key : '');
				write(sessionStorage, KEY, sent.keep ? '' : sent.key);
			}
			sent = null;
			token = '';
			field('pass').value = '';
			field('code').value = '';
			box.close();
			document.getElementById('canvas').focus();
		},
		falhou(why) {
			if (!sent) return false;
			const auth = sent.auth;
			sent = null;
			if (why === 'NOVO') show('novo');
			else if (!auth) { write(localStorage, NAME, ''); show('entrar', why); } else show(mode, why);
			return true;
		},
	};
})();
