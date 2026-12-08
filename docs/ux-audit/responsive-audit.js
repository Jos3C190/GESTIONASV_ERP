/*
 * Auditoría responsive de GestionaSV (herramienta de desarrollo, no se carga en la app).
 *
 * Uso: iniciar sesión en http://localhost:5173, elegir la empresa, abrir la consola del navegador y pegar
 * este archivo. Después:
 *
 *   const r = await uxAudit('/customers', 375);        // una ruta
 *   await uxAuditAll(['/customers', '/sales'], [375, 768, 1280]);
 *   uxAuditReport();                                     // resumen en texto
 *
 * Cada ruta se carga en un iframe del ancho pedido (misma sesión) y se mide:
 *   - MAIN+n: scroll horizontal del contenedor de la app (`[data-app-scroll-container]`).
 *   - OVER:   elementos que salen del viewport sin un contenedor con scroll propio.
 *   - CLIP:   hijos que exceden un contenedor `overflow: hidden` sin `text-overflow: ellipsis`.
 *   - SMALL:  controles de menos de 32 px (solo a 768 px o menos).
 *
 * Hay un iframe por ancho: la primera ruta arranca la app y las siguientes navegan dentro de ella.
 *   - NOLABEL: campos sin nombre accesible (label, aria-label, aria-labelledby o title).
 *   - TABLE:  tablas más anchas que la pantalla sin scroll propio.
 */
(() => {
  const describe = (el) => {
    const cls = typeof el.className === 'string' ? el.className : '';
    const text = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('placeholder') || '')
      .trim()
      .replace(/\s+/g, ' ')
      .slice(0, 40);
    return `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''} "${text}" [${cls.slice(0, 60)}]`;
  };

  // One frame per width, reused: the first load boots the app, later routes navigate client-side
  // (a full reload per route costs ~20 s of session and company context).
  const frames = {};
  async function frameAt(path, width, height) {
    let frame = frames[width];
    if (!frame || !frame.isConnected) {
      frame = document.createElement('iframe');
      frame.style.cssText = `position:fixed;left:0;top:0;width:${width}px;height:${height}px;z-index:99999;border:0;opacity:0.01;pointer-events:none`;
      frame.src = path;
      document.body.appendChild(frame);
      await new Promise((resolve) => (frame.onload = resolve));
      frames[width] = frame;
      return frame;
    }
    const d = frame.contentDocument;
    const link = d.createElement('a');
    link.href = path;
    d.body.appendChild(link);
    link.click();
    link.remove();
    for (let t = 0; t < 5000 && frame.contentWindow.location.pathname !== path; t += 100) {
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    return frame;
  }

  async function uxAudit(path, width, height = 800, waitMs = 1500) {
    const frame = await frameAt(path, width, height);
    const d = frame.contentDocument;
    const w = frame.contentWindow;
    d.querySelector('[data-app-scroll-container]')?.scrollTo(0, 0);
    let elapsed = 0;
    while (elapsed < 10000) {
      await new Promise((resolve) => setTimeout(resolve, 500));
      elapsed += 500;
      if (elapsed >= waitMs && !d.querySelector('.skeleton, [aria-busy="true"]')) break;
    }
    const vw = d.documentElement.clientWidth;
    const main = d.querySelector('[data-app-scroll-container]');
    const res = {
      path,
      width,
      url: w.location.pathname,
      mainOverflow: main ? main.scrollWidth - main.clientWidth : null,
      docOverflow: d.documentElement.scrollWidth - vw,
      issues: []
    };
    const scrollAncestor = (el) => {
      for (let p = el.parentElement; p && p !== d.body; p = p.parentElement) {
        if (p.hasAttribute('data-app-scroll-container') || p.hasAttribute('data-app-page')) continue;
        if (/(auto|scroll|hidden|clip)/.test(w.getComputedStyle(p).overflowX)) return p;
      }
      return null;
    };

    const over = [];
    for (const el of d.body.querySelectorAll('*')) {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      const cs = w.getComputedStyle(el);
      if (cs.position === 'fixed' || cs.visibility === 'hidden') continue;
      if ((r.right > vw + 1 || r.left < -1) && !scrollAncestor(el)) over.push(el);
    }
    for (const el of over.filter((el) => !over.some((o) => o !== el && o.contains(el))).slice(0, 8)) {
      res.issues.push(`OVER ${Math.round(el.getBoundingClientRect().right - vw)}px ${describe(el)}`);
    }

    if (width <= 768) {
      const small = [];
      for (const el of d.querySelectorAll('button, a[href], input:not([type=hidden]), select, [role=button]')) {
        const r = el.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        const inlineLink = el.tagName === 'A' && r.height >= 20 && el.closest('p,td,li');
        // At tablet width the sidebar is a pointer-first navigation list; its 32 px rows are fine.
        if (width >= 768 && el.closest('[data-app-global-chrome]')) continue;
        if ((r.height < 32 || r.width < 32) && !inlineLink) {
          small.push(`${describe(el)} ${Math.round(r.width)}x${Math.round(r.height)}`);
        }
      }
      if (small.length) res.issues.push(`SMALL(${small.length}) ${small.slice(0, 6).join(' | ')}`);
    }

    const unlabeled = [];
    for (const el of d.querySelectorAll('input:not([type=hidden]), select, textarea')) {
      const r = el.getBoundingClientRect();
      if (!r.width && !el.matches('[type=checkbox],[type=radio]')) continue;
      const named =
        el.getAttribute('aria-label') ||
        el.getAttribute('aria-labelledby') ||
        el.closest('label') ||
        (el.id && d.querySelector(`label[for="${CSS.escape(el.id)}"]`)) ||
        el.getAttribute('title');
      if (!named) unlabeled.push(describe(el));
    }
    if (unlabeled.length) res.issues.push(`NOLABEL(${unlabeled.length}) ${unlabeled.slice(0, 5).join(' | ')}`);

    const clips = [];
    for (const el of d.body.querySelectorAll('*')) {
      const cs = w.getComputedStyle(el);
      if (!/(hidden|clip)/.test(cs.overflowX) || cs.textOverflow === 'ellipsis') continue;
      if (el.closest('.sr-only')) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 20 || r.height < 10 || el.scrollWidth <= el.clientWidth + 4) continue;
      const kids = [...el.querySelectorAll('button,a,input,select,label,span,p,td,th,h1,h2,h3')].filter((k) => {
        const kr = k.getBoundingClientRect();
        return (
          kr.width &&
          kr.right > r.right + 2 &&
          w.getComputedStyle(k).textOverflow !== 'ellipsis' &&
          !k.closest('[class*=truncate]') &&
          // A child inside its own scroll container (a table that scrolls) is not clipped.
          scrollAncestor(k) === el
        );
      });
      if (kids.length) clips.push(`${describe(el)} -> ${describe(kids[0])}`);
    }
    if (clips.length) res.issues.push(`CLIP(${clips.length}) ${clips.slice(0, 4).join(' || ')}`);

    for (const table of d.querySelectorAll('table')) {
      const r = table.getBoundingClientRect();
      if (r.width > vw && !scrollAncestor(table)) res.issues.push(`TABLE wide ${Math.round(r.width)}`);
    }
    res.h1 = (d.querySelector('h1')?.innerText || '').slice(0, 50);
    return res;
  }

  window.uxResults = window.uxResults || {};
  window.uxAudit = uxAudit;
  window.uxAuditAll = async (paths, widths = [375, 768, 1280]) => {
    for (const width of widths) {
      for (const path of paths) {
        try {
          window.uxResults[`${path}@${width}`] = await uxAudit(path, width);
        } catch (error) {
          window.uxResults[`${path}@${width}`] = { path, width, error: String(error), issues: [] };
        }
      }
    }
    for (const width of widths) frames[width]?.remove();
    return window.uxResults;
  };
  window.uxAuditReport = (includeSmall = true) =>
    Object.entries(window.uxResults)
      .map(([key, r]) => {
        const overflow = r.mainOverflow > 0 || r.docOverflow > 0 ? ` MAIN+${r.mainOverflow}/DOC+${r.docOverflow}` : '';
        const issues = r.issues.filter((i) => includeSmall || !i.startsWith('SMALL'));
        if (!overflow && !issues.length && !r.error) return null;
        return `${key}${overflow}${r.error ? ' ERROR ' + r.error : ''}\n   ${issues.join('\n   ')}`;
      })
      .filter(Boolean)
      .join('\n');
})();
