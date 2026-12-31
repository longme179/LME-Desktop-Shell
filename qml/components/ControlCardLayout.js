.pragma library

function clampNonNeg(value) {
    const n = Number(value);
    return Number.isFinite(n) ? Math.max(0, n) : 0;
}

function pack(cards, width, colGap, rowGap, minTwoColWidth) {
    const W = clampNonNeg(width);
    const cg = Math.min(W, clampNonNeg(colGap));
    const rg = clampNonNeg(rowGap);
    const rawMinTwo = Number(minTwoColWidth);
    const minTwo = Number.isFinite(rawMinTwo) && rawMinTwo > 0 ? rawMinTwo : 500;
    const columns = W >= minTwo ? 2 : 1;
    const items = {};
    const visibleCards = (Array.isArray(cards) ? cards : []).filter(
        c => c && c.visible && typeof c.id === "string" && c.id.length > 0
    );

    if (visibleCards.length === 0) {
        return { columns: columns, height: 0, items: items };
    }

    if (columns === 1) {
        let cursorY = 0;
        for (let i = 0; i < visibleCards.length; i++) {
            const c = visibleCards[i];
            const h = clampNonNeg(c.height);
            items[c.id] = { x: 0, y: cursorY, width: W, span: 1, col: 0 };
            cursorY += h + rg;
        }
        return { columns: 1, height: cursorY > 0 ? cursorY - rg : 0, items: items };
    }

    const colWidth = Math.max(0, (W - cg) / 2);
    let cursorY = 0;

    function isFull(c) {
        return c.size === "full" || c.wantsFull === true;
    }

    function placeFull(c, y) {
        const h = clampNonNeg(c.height);
        items[c.id] = { x: 0, y: y, width: W, span: 2, col: 0 };
        return y + h + rg;
    }

    function flushRun(run) {
        if (run.length === 0) return;
        if (run.length === 1) {
            cursorY = placeFull(run[0], cursorY);
            return;
        }
        const colY = [cursorY, cursorY];
        for (let i = 0; i < run.length - 1; i++) {
            const c = run[i];
            const h = clampNonNeg(c.height);
            const col = colY[0] <= colY[1] ? 0 : 1;
            items[c.id] = {
                x: col * (colWidth + cg),
                y: colY[col],
                width: colWidth,
                span: 1,
                col: col
            };
            colY[col] += h + rg;
        }
        const last = run[run.length - 1];
        const shortY = Math.min(colY[0], colY[1]);
        const tallY = Math.max(colY[0], colY[1]);
        if (tallY - shortY <= 48) {
            cursorY = placeFull(last, tallY);
        } else {
            const h = clampNonNeg(last.height);
            const col = colY[0] <= colY[1] ? 0 : 1;
            items[last.id] = {
                x: col * (colWidth + cg),
                y: colY[col],
                width: colWidth,
                span: 1,
                col: col
            };
            colY[col] += h + rg;
            cursorY = Math.max(colY[0], colY[1]);
        }
    }

    let run = [];
    for (let i = 0; i < visibleCards.length; i++) {
        const c = visibleCards[i];
        if (isFull(c)) {
            flushRun(run);
            run = [];
            cursorY = placeFull(c, cursorY);
        } else {
            run.push(c);
        }
    }
    flushRun(run);

    return { columns: 2, height: cursorY > 0 ? cursorY - rg : 0, items: items };
}
