import { test, expect, request } from "@playwright/test";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const FRONTEND_ORIGIN = "http://localhost:3000";
const TEST_EMAIL = "user@example.com";
const TEST_PASSWORD = "AzerothCore-Test-123";

function extractRefreshToken(setCookieHeader: string | undefined): string {
    const match = setCookieHeader?.match(/(?:^|,\s*)refresh_token=([^;]+)/);

    if (!match) {
        throw new Error("O backend não retornou o cookie refresh_token.");
    }

    return match[1];
}

test("deve realizar login e receber cookie de refresh", async ({
    page,
    context,
}) => {
    await page.goto("/login");

    await page.locator("#email").fill(TEST_EMAIL);
    await page.locator("#password").fill(TEST_PASSWORD);

    const [loginResponse] = await Promise.all([
        page.waitForResponse(
            (response) =>
                response.url().includes("/auth/login") &&
                response.request().method() === "POST",
        ),
        page.getByRole("button", { name: "Entrar" }).click(),
    ]);

    expect(loginResponse.status()).toBe(200);

    await expect(page).toHaveURL(/\/dashboard$/);

    const cookies = await context.cookies();
    const refreshCookie = cookies.find(
        (cookie) => cookie.name === "refresh_token",
    );

    expect(refreshCookie).toBeDefined();
    expect(refreshCookie?.httpOnly).toBe(true);
});

test("deve restaurar a sessão após recarregar a página", async ({
    page,
}) => {
    await page.goto("/login");

    await page.locator("#email").fill(TEST_EMAIL);
    await page.locator("#password").fill(TEST_PASSWORD);

    await page.getByRole("button", { name: "Entrar" }).click();

    await expect(page).toHaveURL(/\/dashboard$/);

    await page.reload();

    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(
        page.getByRole("link", { name: "Azeroth Core Knowledge" }),
    ).toBeVisible();
});

test("deve renovar o access token após receber 401 e repetir a requisição", async ({
    page,
}) => {
    await page.goto("/login");

    // Aguarda a inicialização da autenticação terminar.
    await page.getByRole("button", { name: "Entrar" }).waitFor({
        state: "visible",
    });

    await page.locator("#email").fill(TEST_EMAIL);
    await page.locator("#password").fill(TEST_PASSWORD);

    let meRequests = 0;
    let refreshRequests = 0;

    // Simula a expiração do access token na primeira chamada.
    await page.route("**/auth/me", async (route) => {
        meRequests++;

        if (meRequests === 1) {
            await route.fulfill({
                status: 401,
                contentType: "application/json",
                body: JSON.stringify({
                    detail: "Token expired",
                }),
            });

            return;
        }

        await route.continue();
    });

    // Observa a renovação real no backend.
    page.on("request", (request) => {
        if (
            request.url().includes("/auth/refresh") &&
            request.method() === "POST"
        ) {
            refreshRequests++;
        }
    });

    const [loginResponse] = await Promise.all([
        page.waitForResponse(
            (response) =>
                response.url().includes("/auth/login") &&
                response.request().method() === "POST",
        ),
        page.getByRole("button", { name: "Entrar" }).click(),
    ]);

    expect(loginResponse.status()).toBe(200);

    await expect(page).toHaveURL(/\/dashboard$/);

    await expect.poll(() => meRequests).toBe(2);
    await expect.poll(() => refreshRequests).toBe(1);

    await expect(
        page.getByRole("link", { name: "Azeroth Core Knowledge" }),
    ).toBeVisible();
});

test("deve bloquear acesso às rotas privadas sem autenticação", async ({
    page,
}) => {
    const protectedRoutes = [
        "/dashboard",
        "/projects",
        "/researches",
    ];

    for (const route of protectedRoutes) {
        await page.goto(route);

        await expect(page).toHaveURL(/\/login$/);
        await expect(
            page.getByRole("button", { name: "Entrar" }),
        ).toBeVisible();
    }
});

test("deve permitir navegar entre páginas autenticadas", async ({
    page,
}) => {
    await page.goto("/login");

    await page.getByRole("button", { name: "Entrar" }).waitFor({
        state: "visible",
    });

    await page.locator("#email").fill(TEST_EMAIL);
    await page.locator("#password").fill(TEST_PASSWORD);

    await page.getByRole("button", { name: "Entrar" }).click();

    await expect(page).toHaveURL(/\/dashboard$/);

    // Dashboard
    await expect(
        page.getByRole("link", { name: "Dashboard", exact: true }),
    ).toBeVisible();

    // Projects
    await page.getByRole("link", {
        name: "Projects",
        exact: true,
    }).click();

    await expect(page).toHaveURL(/\/projects$/);

    // Researches
    await page.getByRole("link", {
        name: "Researches",
        exact: true,
    }).click();

    await expect(page).toHaveURL(/\/researches$/);

    // Retorno ao Dashboard
    await page.getByRole("link", {
        name: "Dashboard",
        exact: true,
    }).click();

    await expect(page).toHaveURL(/\/dashboard$/);
});

test("deve permitir acessar os detalhes de um projeto", async ({
    page,
}) => {
    await page.goto("/login");

    await page.getByRole("button", { name: "Entrar" }).waitFor({
        state: "visible",
    });

    await page.locator("#email").fill(TEST_EMAIL);
    await page.locator("#password").fill(TEST_PASSWORD);

    await page.getByRole("button", { name: "Entrar" }).click();

    await expect(page).toHaveURL(/\/dashboard$/);

    await page.getByRole("link", {
        name: "Projects",
        exact: true,
    }).click();

    await expect(page).toHaveURL(/\/projects$/);

    const projectCard = page.locator("article").first();

    await expect(projectCard).toBeVisible();

    await projectCard.getByRole("button", {
        name: "Acessar",
    }).click();

    await expect(page).toHaveURL(/\/projects\/[^/]+$/);

    await expect(
        page.getByRole("link", { name: "Voltar aos projetos" }),
    ).toBeVisible();

    await page.reload();

    await expect(page).toHaveURL(/\/projects\/[^/]+$/);

    await expect(
        page.getByRole("link", { name: "Voltar aos projetos" }),
    ).toBeVisible();
});

test("deve encerrar a sessão, remover o cookie e revogar o refresh token", async ({
    page,
    context,
}) => {
    await page.goto("/login");

    await page.getByRole("button", { name: "Entrar" }).waitFor({
        state: "visible",
    });

    await page.locator("#email").fill(TEST_EMAIL);
    await page.locator("#password").fill(TEST_PASSWORD);
    await page.getByRole("button", { name: "Entrar" }).click();

    await expect(page).toHaveURL(/\/dashboard$/);

    const originalCookie = (await context.cookies()).find(
        (cookie) => cookie.name === "refresh_token",
    );
    expect(originalCookie).toBeDefined();

    await page.getByRole("button", { name: "Menu do usuário" }).click();

    const [logoutResponse] = await Promise.all([
        page.waitForResponse(
            (response) =>
                response.url().includes("/auth/logout") &&
                response.request().method() === "POST",
        ),
        page.getByRole("button", { name: "Encerrar sessão" }).click(),
    ]);

    expect(logoutResponse.status()).toBe(204);
    await expect(page).toHaveURL(/\/login$/);

    await expect.poll(async () => {
        const cookies = await context.cookies();
        return cookies.some((cookie) => cookie.name === "refresh_token");
    }).toBe(false);

    // Confirma no backend que o refresh token anterior foi revogado.
    const apiContext = await request.newContext();

    try {
        const refreshResponse = await apiContext.post(
            `${API_URL}/auth/refresh`,
            {
                headers: {
                    Origin: FRONTEND_ORIGIN,
                    Cookie: `refresh_token=${originalCookie!.value}`,
                },
            },
        );

        expect(refreshResponse.status()).toBe(401);
    } finally {
        await apiContext.dispose();
    }
});

test("deve detectar a reutilização de refresh token e revogar toda a sessão", async ({
    page,
}) => {
    await page.goto("/login");

    await page.getByRole("button", { name: "Entrar" }).waitFor({
        state: "visible",
    });

    await page.locator("#email").fill(TEST_EMAIL);
    await page.locator("#password").fill(TEST_PASSWORD);
    await page.getByRole("button", { name: "Entrar" }).click();

    await expect(page).toHaveURL(/\/dashboard$/);

    const originalCookie = (await page.context().cookies()).find(
        (cookie) => cookie.name === "refresh_token",
    );
    expect(originalCookie).toBeDefined();

    const apiContext = await request.newContext();

    try {
        // Primeira utilização: o token original deve ser rotacionado.
        const firstRefresh = await apiContext.post(
            `${API_URL}/auth/refresh`,
            {
                headers: {
                    Origin: FRONTEND_ORIGIN,
                    Cookie: `refresh_token=${originalCookie!.value}`,
                },
            },
        );

        expect(firstRefresh.status()).toBe(200);

        const rotatedToken = extractRefreshToken(
            firstRefresh.headers()["set-cookie"],
        );
        expect(rotatedToken).not.toBe(originalCookie!.value);

        // Segunda utilização do token antigo: deve detectar reutilização.
        const replayResponse = await apiContext.post(
            `${API_URL}/auth/refresh`,
            {
                headers: {
                    Origin: FRONTEND_ORIGIN,
                    Cookie: `refresh_token=${originalCookie!.value}`,
                },
            },
        );

        expect(replayResponse.status()).toBe(401);
        expect(await replayResponse.json()).toMatchObject({
            detail: "Refresh token reuse detected. Session revoked.",
        });

        // O token recém-rotacionado também deve falhar: toda a sessão foi revogada.
        const rotatedTokenResponse = await apiContext.post(
            `${API_URL}/auth/refresh`,
            {
                headers: {
                    Origin: FRONTEND_ORIGIN,
                    Cookie: `refresh_token=${rotatedToken}`,
                },
            },
        );

        expect(rotatedTokenResponse.status()).toBe(401);
    } finally {
        await apiContext.dispose();
    }
});
