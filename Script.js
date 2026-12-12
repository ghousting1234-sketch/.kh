--[[
    CODEIFY AI PANEL
    Cole sua key em CONFIG.ApiKey ou use a caixa da UI.
    Requer executor com suporte a request / syn.request / http_request.
]]

local HttpService = game:GetService("HttpService")
local CoreGui = game:GetService("CoreGui")
local Players = game:GetService("Players")
local LocalPlayer = Players.LocalPlayer

local httpRequest = (syn and syn.request) or request or http_request

local BASE = "https://codeify.cc/v1"
local CHAT_URL = BASE .. "/chat/completions"
local MODELS_URL = BASE .. "/models"

local CONFIG = {
    ApiKey = "",                      -- opcional: cole aqui para não digitar toda vez
    Model = "claude-opus-5-5-free",   -- modelo inicial
    FallbackModel = "claude-opus-5-5",
    SystemPrompt = "Voce e um assistente util dentro do Roblox. Responda em portugues, curto e direto.",
    MaxHistoryMessages = 12,
    MaxTokens = 1200,
    Temperature = 0.7,
    Cooldown = 1.5,
}

local history = {}
local busy = false

--------------------------------------------------------------------------------
-- HTTP helpers
--------------------------------------------------------------------------------
local function call(method, url, key, body)
    local opts = {
        Url = url,
        Method = method,
        Headers = {
            ["Content-Type"] = "application/json",
            ["Authorization"] = "Bearer " .. key,
        },
    }
    if body then
        opts.Body = HttpService:JSONEncode(body)
    end
    return pcall(function()
        return httpRequest(opts)
    end)
end

local function errorOf(res)
    local ok, decoded = pcall(HttpService.JSONDecode, HttpService, res.Body)
    if ok and type(decoded) == "table" then
        if decoded.error then
            if type(decoded.error) == "table" then
                return tostring(decoded.error.message or decoded.error.type or res.StatusCode)
            end
            return tostring(decoded.error)
        end
        if decoded.message then
            return tostring(decoded.message)
        end
    end
    return tostring(res.StatusCode) .. " " .. tostring(res.Body)
end

local function textOf(message)
    local c = message and message.content
    if type(c) == "string" then
        return c
    end
    if type(c) == "table" then
        local out = {}
        for _, part in ipairs(c) do
            if type(part) == "string" then
                table.insert(out, part)
            elseif type(part) == "table" and part.text then
                table.insert(out, part.text)
            end
        end
        return table.concat(out, "")
    end
    return nil
end

--------------------------------------------------------------------------------
-- UI
--------------------------------------------------------------------------------
local parentGui = (pcall(function() return CoreGui end) and CoreGui) or LocalPlayer:WaitForChild("PlayerGui")
if parentGui:FindFirstChild("CodeifyGui") then
    parentGui.CodeifyGui:Destroy()
end

local ScreenGui = Instance.new("ScreenGui")
ScreenGui.Name = "CodeifyGui"
ScreenGui.ResetOnSpawn = false
ScreenGui.Parent = parentGui

local Main = Instance.new("Frame")
Main.Size = UDim2.new(0, 320, 0, 470)
Main.Position = UDim2.new(0.5, -160, 0.5, -235)
Main.BackgroundColor3 = Color3.fromRGB(18, 18, 20)
Main.BorderSizePixel = 0
Main.Active = true
Main.Draggable = true
Main.Parent = ScreenGui

local mainCorner = Instance.new("UICorner")
mainCorner.CornerRadius = UDim.new(0, 14)
mainCorner.Parent = Main

local Title = Instance.new("TextLabel")
Title.Size = UDim2.new(1, -80, 0, 38)
Title.Position = UDim2.new(0, 12, 0, 0)
Title.BackgroundTransparency = 1
Title.Text = "Codeify AI"
Title.Font = Enum.Font.GothamBold
Title.TextSize = 15
Title.TextColor3 = Color3.fromRGB(255, 255, 255)
Title.TextXAlignment = Enum.TextXAlignment.Left
Title.Parent = Main

local Close = Instance.new("TextButton")
Close.Size = UDim2.new(0, 28, 0, 28)
Close.Position = UDim2.new(1, -36, 0, 5)
Close.BackgroundColor3 = Color3.fromRGB(200, 50, 50)
Close.Text = "X"
Close.Font = Enum.Font.GothamBold
Close.TextSize = 14
Close.TextColor3 = Color3.fromRGB(255, 255, 255)
Close.Parent = Main
local closeCorner = Instance.new("UICorner")
closeCorner.CornerRadius = UDim.new(0, 6)
closeCorner.Parent = Close

local KeyBox = Instance.new("TextBox")
KeyBox.Size = UDim2.new(1, -80, 0, 28)
KeyBox.Position = UDim2.new(0, 12, 0, 44)
KeyBox.BackgroundColor3 = Color3.fromRGB(32, 32, 36)
KeyBox.TextColor3 = Color3.fromRGB(255, 255, 255)
KeyBox.PlaceholderText = "sk-codeify-..."
KeyBox.Text = CONFIG.ApiKey
KeyBox.TextSize = 12
KeyBox.Font = Enum.Font.Code
KeyBox.ClearTextOnFocus = false
KeyBox.Parent = Main
local keyCorner = Instance.new("UICorner")
keyCorner.CornerRadius = UDim.new(0, 6)
keyCorner.Parent = KeyBox

local Apply = Instance.new("TextButton")
Apply.Size = UDim2.new(0, 56, 0, 28)
Apply.Position = UDim2.new(1, -68, 0, 44)
Apply.BackgroundColor3 = Color3.fromRGB(0, 180, 90)
Apply.Text = "Aplicar"
Apply.Font = Enum.Font.GothamBold
Apply.TextSize = 12
Apply.TextColor3 = Color3.fromRGB(255, 255, 255)
Apply.Parent = Main
local applyCorner = Instance.new("UICorner")
applyCorner.CornerRadius = UDim.new(0, 6)
applyCorner.Parent = Apply

local ModelBox = Instance.new("TextBox")
ModelBox.Size = UDim2.new(1, -80, 0, 26)
ModelBox.Position = UDim2.new(0, 12, 0, 78)
ModelBox.BackgroundColor3 = Color3.fromRGB(26, 26, 30)
ModelBox.TextColor3 = Color3.fromRGB(180, 200, 255)
ModelBox.PlaceholderText = "modelo (ex: claude-opus-5-5-free)"
ModelBox.Text = CONFIG.Model
ModelBox.TextSize = 12
ModelBox.Font = Enum.Font.Code
ModelBox.ClearTextOnFocus = false
ModelBox.Parent = Main
local modelCorner = Instance.new("UICorner")
modelCorner.CornerRadius = UDim.new(0, 6)
modelCorner.Parent = ModelBox

local FreeBtn = Instance.new("TextButton")
FreeBtn.Size = UDim2.new(0, 56, 0, 26)
FreeBtn.Position = UDim2.new(1, -68, 0, 78)
FreeBtn.BackgroundColor3 = Color3.fromRGB(70, 70, 80)
FreeBtn.Text = "Grátis"
FreeBtn.Font = Enum.Font.GothamBold
FreeBtn.TextSize = 11
FreeBtn.TextColor3 = Color3.fromRGB(255, 255, 255)
FreeBtn.Parent = Main
local freeCorner = Instance.new("UICorner")
freeCorner.CornerRadius = UDim.new(0, 6)
freeCorner.Parent = FreeBtn

local Scroll = Instance.new("ScrollingFrame")
Scroll.Size = UDim2.new(1, -24, 0, 246)
Scroll.Position = UDim2.new(0, 12, 0, 112)
Scroll.BackgroundColor3 = Color3.fromRGB(24, 24, 27)
Scroll.BorderSizePixel = 0
Scroll.CanvasSize = UDim2.new(0, 0, 0, 0)
Scroll.AutomaticCanvasSize = Enum.AutomaticSize.Y
Scroll.ScrollBarThickness = 4
Scroll.Parent = Main
local scrollCorner = Instance.new("UICorner")
scrollCorner.CornerRadius = UDim.new(0, 8)
scrollCorner.Parent = Scroll

local Output = Instance.new("TextLabel")
Output.Size = UDim2.new(1, -12, 0, 0)
Output.Position = UDim2.new(0, 6, 0, 4)
Output.BackgroundTransparency = 1
Output.AutomaticSize = Enum.AutomaticSize.Y
Output.TextWrapped = true
Output.TextXAlignment = Enum.TextXAlignment.Left
Output.TextYAlignment = Enum.TextYAlignment.Top
Output.TextColor3 = Color3.fromRGB(225, 225, 230)
Output.Font = Enum.Font.Gotham
Output.TextSize = 13
Output.Text = if httpRequest
    then "1) Cole a key da Codeify e clique em Aplicar.\n2) Clique em Grátis para listar os modelos em promoção.\n3) Escreva sua pergunta abaixo."
    else "Seu executor nao suporta request/syn.request/http_request."
Output.Parent = Scroll

local Input = Instance.new("TextBox")
Input.Size = UDim2.new(1, -90, 0, 34)
Input.Position = UDim2.new(0, 12, 0, 368)
Input.BackgroundColor3 = Color3.fromRGB(36, 36, 40)
Input.TextColor3 = Color3.fromRGB(255, 255, 255)
Input.PlaceholderText = "Digite sua mensagem..."
Input.TextSize = 13
Input.Font = Enum.Font.Gotham
Input.Text = ""
Input.ClearTextOnFocus = false
Input.Parent = Main
local inputCorner = Instance.new("UICorner")
inputCorner.CornerRadius = UDim.new(0, 8)
inputCorner.Parent = Input

local Send = Instance.new("TextButton")
Send.Size = UDim2.new(0, 66, 0, 34)
Send.Position = UDim2.new(1, -78, 0, 368)
Send.BackgroundColor3 = Color3.fromRGB(0, 140, 255)
Send.Text = "Enviar"
Send.Font = Enum.Font.GothamBold
Send.TextSize = 13
Send.TextColor3 = Color3.fromRGB(255, 255, 255)
Send.Parent = Main
local sendCorner = Instance.new("UICorner")
sendCorner.CornerRadius = UDim.new(0, 8)
sendCorner.Parent = Send

local ClearBtn = Instance.new("TextButton")
ClearBtn.Size = UDim2.new(1, -24, 0, 26)
ClearBtn.Position = UDim2.new(0, 12, 0, 410)
ClearBtn.BackgroundColor3 = Color3.fromRGB(44, 44, 50)
ClearBtn.Text = "Limpar conversa"
ClearBtn.Font = Enum.Font.Gotham
ClearBtn.TextSize = 12
ClearBtn.TextColor3 = Color3.fromRGB(210, 210, 215)
ClearBtn.Parent = Main
local clearCorner = Instance.new("UICorner")
clearCorner.CornerRadius = UDim.new(0, 6)
clearCorner.Parent = ClearBtn

local Status = Instance.new("TextLabel")
Status.Size = UDim2.new(1, -24, 0, 20)
Status.Position = UDim2.new(0, 12, 1, -26)
Status.BackgroundTransparency = 1
Status.Text = "pronto"
Status.Font = Enum.Font.Gotham
Status.TextSize = 11
Status.TextColor3 = Color3.fromRGB(130, 130, 140)
Status.TextXAlignment = Enum.TextXAlignment.Left
Status.Parent = Main

local function say(text)
    Output.Text = text
    task.defer(function()
        Scroll.CanvasPosition = Vector2.new(0, Scroll.AbsoluteCanvasSize.Y)
    end)
end

local function typeOut(text)
    local shown = ""
    for i = 1, #text, 2 do
        shown = string.sub(text, 1, i + 1)
        Output.Text = shown
        task.wait(0.008)
    end
    Output.Text = text
    task.defer(function()
        Scroll.CanvasPosition = Vector2.new(0, Scroll.AbsoluteCanvasSize.Y)
    end)
end

--------------------------------------------------------------------------------
-- Ações
--------------------------------------------------------------------------------
local function listFreeModels()
    local key = KeyBox.Text
    if key == "" then
        say("Informe a key primeiro.")
        return
    end
    Status.Text = "listando modelos..."
    local ok, res = call("GET", MODELS_URL, key, nil)
    if not ok or not res then
        Status.Text = "falha de conexao"
        say("Nao foi possivel conectar na Codeify.")
        return
    end
    if res.StatusCode ~= 200 then
        Status.Text = "erro " .. tostring(res.StatusCode)
        say("Erro ao listar modelos: " .. errorOf(res))
        return
    end

    local decodedOk, decoded = pcall(HttpService.JSONDecode, HttpService, res.Body)
    if not decodedOk or type(decoded) ~= "table" or type(decoded.data) ~= "table" then
        Status.Text = "resposta invalida"
        say("Resposta inesperada de /v1/models.")
        return
    end

    local free = {}
    for _, entry in ipairs(decoded.data) do
        local id = type(entry) == "table" and entry.id
        if type(id) == "string" and string.find(id, "%-free$") then
            table.insert(free, id)
        end
    end

    Status.Text = "pronto"
    if #free == 0 then
        say("Nenhum modelo -free ativo agora. A promo expirou.\nUse o modelo pago, ex: " .. CONFIG.FallbackModel)
        ModelBox.Text = CONFIG.FallbackModel
        return
    end

    ModelBox.Text = free[1]
    say("Modelos gratis disponiveis:\n\n" .. table.concat(free, "\n") .. "\n\nUsei o primeiro. Troque no campo acima se quiser.")
end

local function ask()
    if busy or not httpRequest then
        return
    end

    local key = KeyBox.Text
    local model = ModelBox.Text
    local text = Input.Text

    if key == "" then
        say("Informe a key da Codeify e clique em Aplicar.")
        return
    end
    if text == "" then
        return
    end

    busy = true
    Status.Text = "gerando..."
    Input.Text = ""
    say("pensando...")

    table.insert(history, { role = "user", content = text })
    while #history > CONFIG.MaxHistoryMessages do
        table.remove(history, 1)
    end

    local messages = { { role = "system", content = CONFIG.SystemPrompt } }
    for _, m in ipairs(history) do
        table.insert(messages, m)
    end

    local payload = {
        model = model,
        messages = messages,
        max_tokens = CONFIG.MaxTokens,
        temperature = CONFIG.Temperature,
    }

    local ok, res = call("POST", CHAT_URL, key, payload)

    if not ok or not res then
        busy = false
        Status.Text = "falha de conexao"
        say("Erro de conexao com a Codeify.")
        return
    end

    if res.StatusCode == 200 then
        local decodedOk, decoded = pcall(HttpService.JSONDecode, HttpService, res.Body)
        local reply = decodedOk and decoded and decoded.choices and decoded.choices[1]
            and textOf(decoded.choices[1].message)

        if reply and reply ~= "" then
            table.insert(history, { role = "assistant", content = reply })
            typeOut(reply)
            Status.Text = "pronto"
        else
            Status.Text = "resposta vazia"
            say("A resposta veio vazia ou em formato inesperado.")
        end
    elseif res.StatusCode == 401 or res.StatusCode == 403 then
        Status.Text = "key invalida"
        say("Key recusada (" .. tostring(res.StatusCode) .. "). Confira a key e clique em Aplicar.")
    elseif res.StatusCode == 429 then
        Status.Text = "rate limit"
        say("Limite de requisicoes atingido (429). Espere e tente de novo.")
    elseif res.StatusCode == 404 then
        Status.Text = "modelo indisponivel"
        say("Modelo \"" .. model .. "\" nao existe ou a promo caiu.\nClique em Grátis para ver o que esta ativo.")
    else
        Status.Text = "erro " .. tostring(res.StatusCode)
        say("Erro " .. tostring(res.StatusCode) .. ":\n" .. errorOf(res))
    end

    task.delay(CONFIG.Cooldown, function()
        busy = false
    end)
end

Send.MouseButton1Click:Connect(ask)
Input.FocusLost:Connect(function(enterPressed)
    if enterPressed then
        ask()
    end
end)
FreeBtn.MouseButton1Click:Connect(listFreeModels)
Apply.MouseButton1Click:Connect(function()
    if KeyBox.Text == "" then
        say("Digite a key antes de aplicar.")
    else
        say("Key aplicada. Clique em Grátis para ver os modelos disponiveis.")
    end
end)
ClearBtn.MouseButton1Click:Connect(function()
    history = {}
    say("Conversa limpa.")
end)
Close.MouseButton1Click:Connect(function()
    ScreenGui:Destroy()
end)
