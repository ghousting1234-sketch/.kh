--=====================================================================
-- JOVIZEIRA AI | Natural Disaster Survival
-- Base estrutural reutilizada de NEXUS HUB
-- Creditos da base original: Angel e PH
-- Adaptacao NDS + OVERPOWERED: JOVIZEIRA AI
-- v6.0 | Fundo corrigido + GodMode + Fly + Fling + Pull Tools/Vehicles
--       + tentativa de ativacao de desastres via remotes + nilinstances
--=====================================================================

-- NOTA SOBRE A KEY:
-- Mantida a validacao local da Source original (24 horas).
-- Uma key embutida no cliente NAO e autenticacao segura.
-- Para distribuicao real, substitua VALID_KEYS por validacao HTTPS
-- em um backend seu. Nao coloque segredo de servidor nesta Source.

local loadstringFn = loadstring or load
local tickFn = tick or os.clock
if not table.clear then
    table.clear = function(t) for k in pairs(t) do t[k] = nil end end
end

local RUN_ID = tostring(tickFn()) .. tostring(math.random(1000, 9999))
if type(_G.JovizeiraCleanup) == "function" then
    pcall(_G.JovizeiraCleanup)
end
_G.JovizeiraRunId = RUN_ID
local function Alive()
    return _G.JovizeiraRunId == RUN_ID
end

-- [1] WindUI bootstrap reutilizado da Source NEXUS
local WINDUI_URL = "https://github.com/Footagesus/WindUI/releases/latest/download/main.lua"
local function LoadWindUI()
    local ok, src = pcall(function()
        return game:HttpGet(WINDUI_URL)
    end)
    if not ok or type(src) ~= "string" then
        error("Nao foi possivel baixar WindUI: " .. tostring(src))
    end
    local fn = loadstringFn(src)
    if type(fn) ~= "function" then
        error("loadstring indisponivel para carregar WindUI")
    end
    return fn()
end

local WindUI = LoadWindUI()

-- [2] Servicos e estado do cliente
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")
local Lighting = game:GetService("Lighting")
local TweenService = game:GetService("TweenService")
local HttpService = game:GetService("HttpService")
local CoreGui = game:GetService("CoreGui")
local Stats = game:GetService("Stats")

local Player = Players.LocalPlayer
local PlayerGui = Player:WaitForChild("PlayerGui")
local IS_MOBILE = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled

local function FitSize(w, h)
    local vp = Vector2.new(1280, 720)
    pcall(function()
        vp = Workspace.CurrentCamera.ViewportSize
    end)
    return UDim2.fromOffset(
        math.floor(math.clamp(w, 300, math.max(300, vp.X * 0.92))),
        math.floor(math.clamp(h, 220, math.max(220, vp.Y * 0.85)))
    )
end

local function CallFirst(obj, names, data)
    if not obj then return nil end
    for _, methodName in ipairs(names) do
        if type(obj[methodName]) == "function" then
            local ok, result = pcall(obj[methodName], obj, data)
            if ok then return result or true end
        end
    end
    return nil
end

local function AddTag(w, d) return CallFirst(w, {"Tag", "CreateTag", "AddTag"}, d) end
local function AddTab(w, d) return CallFirst(w, {"Tab", "AddTab", "CreateTab"}, d) end
local function AddSection(t, d) return CallFirst(t, {"Section", "AddSection", "CreateSection"}, d) end
local function AddParagraph(t, d) return CallFirst(t, {"Paragraph", "AddParagraph", "CreateParagraph"}, d) end
local function AddButton(t, d) return CallFirst(t, {"Button", "AddButton", "CreateButton"}, d) end
local function AddInput(t, d) return CallFirst(t, {"Input", "AddInput", "CreateInput", "TextBox"}, d) end
local function AddToggle(t, d) return CallFirst(t, {"Toggle", "AddToggle", "CreateToggle"}, d) end

local function SetParagraph(p, title, desc)
    if not p or p == true then return end
    pcall(function() p:SetTitle(title) end)
    pcall(function() p:SetDesc(desc) end)
end

local function Notify(data)
    if not WindUI then return end
    if type(WindUI.Notify) == "function" then
        pcall(function() WindUI:Notify(data) end)
    elseif WindUI.Notification and type(WindUI.Notification) == "function" then
        pcall(function() WindUI:Notification(data) end)
    end
end

local function ApplyJovizeiraTheme()
    pcall(function()
        WindUI:AddTheme({
            Name = "Jovizeira",
            Accent = WindUI:Gradient({
                ["0"] = {Color = Color3.fromHex("#d9efff"), Transparency = 0},
                ["50"] = {Color = Color3.fromHex("#50a5ff"), Transparency = 0},
                ["100"] = {Color = Color3.fromHex("#24558f"), Transparency = 0},
            }, {Rotation = 90}),
            Dialog = Color3.fromHex("#0b111c"),
            Outline = Color3.fromHex("#416996"),
            Text = Color3.fromHex("#f5f8ff"),
            Placeholder = Color3.fromHex("#96a0b4"),
            Button = WindUI:Gradient({
                ["0"] = {Color = Color3.fromHex("#244d7d"), Transparency = 0},
                ["100"] = {Color = Color3.fromHex("#17283f"), Transparency = 0},
            }, {Rotation = 90}),
            Icon = Color3.fromHex("#d2e1ff"),
            Toggle = Color3.fromHex("#50a5ff"),
            Slider = Color3.fromHex("#50a5ff"),
            Checkbox = Color3.fromHex("#50a5ff"),
            Primary = Color3.fromHex("#50a5ff"),
            Background = WindUI:Gradient({
                ["0"] = {Color = Color3.fromHex("#080d16"), Transparency = 0.08},
                ["100"] = {Color = Color3.fromHex("#172337"), Transparency = 0.08},
            }, {Rotation = 125}),
            PanelBackground = Color3.fromHex("#121b2a"),
            PanelBackgroundTransparency = 0.18,
            ElementBackground = Color3.fromHex("#1d2a3d"),
            ElementBackgroundTransparency = 0.18,
        })
        WindUI:SetTheme("Jovizeira")
    end)
end
ApplyJovizeiraTheme()

-- [3] Sistema de Key reutilizado da Source: arquivo local + validade 24h
local TimerThread, TimerStop = nil, false
local VALID_KEYS = { ["nexus ybm"] = true }
local SAVE_FILE = "jovizeira_key.txt"
local SAVE_TIME = "jovizeira_key_time.txt"
local KEY_DURATION = 24 * 60 * 60
local SessionKeyUntil = 0

local function Now()
    return os.time and os.time() or math.floor(tickFn())
end

local function CheckKey(key)
    return type(key) == "string" and VALID_KEYS[string.lower(key)] == true
end

local function SaveKeyTime()
    SessionKeyUntil = Now() + KEY_DURATION
    if writefile then pcall(writefile, SAVE_TIME, tostring(Now())) end
end

local function GetKeyTime()
    if isfile and readfile then
        local ok, value = pcall(readfile, SAVE_TIME)
        if ok and value then return tonumber(value) end
    end
    if SessionKeyUntil > 0 then return SessionKeyUntil - KEY_DURATION end
    return nil
end

local function GetRemainingTime()
    local saved = GetKeyTime()
    if not saved then return 0 end
    return math.max(0, KEY_DURATION - (Now() - saved))
end

local function StartKeyTimer()
    TimerStop = false
    if TimerThread then
        pcall(task.cancel, TimerThread)
        TimerThread = nil
    end
    TimerThread = task.spawn(function()
        while Alive() and not TimerStop do
            task.wait(1)
            if GetRemainingTime() <= 0 then
                _G.JovizeiraExpire()
                break
            end
        end
    end)
end

local function FormatTime(seconds)
    seconds = math.max(0, math.floor(seconds))
    return string.format("%02d:%02d:%02d",
        math.floor(seconds / 3600),
        math.floor((seconds % 3600) / 60),
        seconds % 60)
end

local function HasValidKey()
    if not (isfile and readfile) then return false end
    local ok, key = pcall(readfile, SAVE_FILE)
    if not ok or not key or not CheckKey(key) then return false end
    return GetRemainingTime() > 0
end

local function ClearSavedKey()
    pcall(function()
        if delfile and isfile then
            if isfile(SAVE_FILE) then delfile(SAVE_FILE) end
            if isfile(SAVE_TIME) then delfile(SAVE_TIME) end
        end
    end)
end

local function AddKeyBlur()
    pcall(function()
        local old = Lighting:FindFirstChild("JovizeiraKeyBlur")
        if old then old:Destroy() end
        local blur = Instance.new("BlurEffect")
        blur.Name = "JovizeiraKeyBlur"
        blur.Size = 0
        blur.Parent = Lighting
        TweenService:Create(blur, TweenInfo.new(0.35), {Size = 16}):Play()
    end)
end

local function RemoveKeyBlur()
    pcall(function()
        local blur = Lighting:FindFirstChild("JovizeiraKeyBlur")
        if blur then blur:Destroy() end
    end)
end

-- [4] Fundo visual ORIGINAL - CORRIGIDO (bug de AbsoluteSize/timing/ZIndex)
local Log
local NEXUS_IMG = "rbxassetid://6031091004"
local NexusBgThread = nil
local NexusBgs = {}

local function IsWindUiGui(gui)
    return gui and gui:IsA("ScreenGui") and (gui.Name == "WindUI" or string.find(gui.Name, "WindUI", 1, true) ~= nil)
end

local function ApplyJovizeiraBackground()
    if NexusBgThread then pcall(task.cancel, NexusBgThread) end
    for _, h in ipairs(NexusBgs) do
        pcall(function() if h and h.Parent then h:Destroy() end end)
    end
    table.clear(NexusBgs)

    NexusBgThread = task.spawn(function()
        local function parents()
            local out = {}
            pcall(function() table.insert(out, CoreGui) end)
            pcall(function() table.insert(out, PlayerGui) end)
            pcall(function() if gethui then local h = gethui(); if h then table.insert(out, h) end end end)
            return out
        end

        local function decorate(gui)
            if not gui or not gui.Parent then return end
            local vp = Vector2.new(1920, 1080)
            pcall(function() vp = Workspace.CurrentCamera.ViewportSize end)

            -- Espera frames com tamanho real (corrige bug de AbsoluteSize == 0)
            local root, areaMax = nil, 0
            for _ = 1, 8 do
                root, areaMax = nil, 0
                for _, obj in ipairs(gui:GetDescendants()) do
                    if (obj:IsA("Frame") or obj:IsA("CanvasGroup")) and obj.Visible then
                        local a = obj.AbsoluteSize
                        local pos = obj.AbsolutePosition
                        if a.X >= 280 and a.Y >= 200 and a.X <= vp.X * 0.98 and a.Y <= vp.Y * 0.98 then
                            local area = a.X * a.Y
                            if area > areaMax then
                                root, areaMax = obj, area
                            end
                        end
                    end
                end
                if root and areaMax > 50000 then break end
                task.wait(0.12)
            end
            if not root then return end

            local rootPos = root.AbsolutePosition
            local panel, panelArea = nil, 0
            for _, obj in ipairs(root:GetDescendants()) do
                if (obj:IsA("Frame") or obj:IsA("CanvasGroup") or obj:IsA("ScrollingFrame")) and obj.Visible then
                    local pos, a = obj.AbsolutePosition, obj.AbsoluteSize
                    if pos.X >= rootPos.X + 60 and a.X >= 160 and a.Y >= 120 and a.X <= vp.X * 0.98 and a.Y <= vp.Y * 0.98 then
                        local area = a.X * a.Y
                        if area > panelArea then
                            panel, panelArea = obj, area
                        end
                    end
                end
            end
            local container = panel or root
            if container:FindFirstChild("JovizeiraOriginalBackground") then return end

            pcall(function() container.ClipsDescendants = true end)

            local holder = Instance.new("Frame")
            holder.Name = "JovizeiraOriginalBackground"
            holder.BackgroundTransparency = 1
            holder.Size = UDim2.fromScale(1, 1)
            holder.Position = UDim2.fromScale(0, 0)
            holder.ZIndex = 0
            holder.Active = false
            holder.Selectable = false
            holder.ClipsDescendants = true
            holder.Parent = container

            local corner = Instance.new("UICorner")
            corner.CornerRadius = UDim.new(0, 8)
            corner.Parent = holder

            local img = Instance.new("ImageLabel")
            img.Name = "JovizeiraOriginalImage"
            img.Image = NEXUS_IMG
            img.ImageTransparency = 0.42
            img.ImageColor3 = Color3.fromRGB(255, 255, 255)
            img.BackgroundTransparency = 1
            img.Size = UDim2.fromScale(1, 1)
            img.Position = UDim2.fromScale(0, 0)
            img.ZIndex = 0
            img.ScaleType = Enum.ScaleType.Crop
            img.Active = false
            img.Parent = holder

            local grad = Instance.new("UIGradient")
            grad.Transparency = NumberSequence.new({
                NumberSequenceKeypoint.new(0, 0.08),
                NumberSequenceKeypoint.new(0.45, 0.28),
                NumberSequenceKeypoint.new(1, 0.55),
            })
            grad.Rotation = 90
            grad.Parent = img

            table.insert(NexusBgs, holder)
        end

        -- Varias passadas para garantir que a janela ja renderizou
        for pass = 1, 12 do
            if not Alive() then return end
            for _, parent in ipairs(parents()) do
                pcall(function()
                    for _, gui in ipairs(parent:GetChildren()) do
                        if IsWindUiGui(gui) then
                            decorate(gui)
                        end
                    end
                end)
            end
            task.wait(0.35)
        end

        -- Loop leve de manutencao (reaplica se a GUI for recriada)
        while Alive() do
            for _, parent in ipairs(parents()) do
                pcall(function()
                    for _, gui in ipairs(parent:GetChildren()) do
                        if IsWindUiGui(gui) then
                            local has = false
                            for _, d in ipairs(gui:GetDescendants()) do
                                if d.Name == "JovizeiraOriginalBackground" then
                                    has = true
                                    break
                                end
                            end
                            if not has then decorate(gui) end
                        end
                    end
                end)
            end
            task.wait(1.4)
        end
    end)
end

-- [5] Anti-fling defensivo + estado OP
local AntiFlingEnabled = false
local AntiFlingConnection = nil
local GodModeEnabled = false
local GodModeConnection = nil
local FlyEnabled = false
local FlyConnection = nil
local FlyBV, FlyBG = nil, nil
local NoclipEnabled = false
local NoclipConnection = nil
local AutoCollectTools = false
local AutoCollectConnection = nil
local FlingPower = 180

local function SetAntiFling(enabled)
    AntiFlingEnabled = enabled and true or false
    if AntiFlingConnection then
        pcall(function() AntiFlingConnection:Disconnect() end)
        AntiFlingConnection = nil
    end
    if AntiFlingEnabled then
        AntiFlingConnection = RunService.Heartbeat:Connect(function()
            if not Alive() then return end
            local char = Player.Character
            local root = char and char:FindFirstChild("HumanoidRootPart")
            local hum = char and char:FindFirstChildOfClass("Humanoid")
            if root and hum and hum.Health > 0 then
                local velocity = root.AssemblyLinearVelocity
                if velocity.Magnitude > 115 then
                    pcall(function()
                        root.AssemblyLinearVelocity = Vector3.zero
                        root.AssemblyAngularVelocity = Vector3.zero
                    end)
                end
            end
        end)
    end
    Log("Anti-fling local " .. (AntiFlingEnabled and "ativado" or "desativado"))
    Notify({Title = "Anti-fling", Content = AntiFlingEnabled and "Protecao local ativada." or "Protecao desativada.", Duration = 3})
end

-- GodMode OVERPOWERED: trava Health + bloqueia estado de morte + regenera
local function SetGodMode(enabled)
    GodModeEnabled = enabled and true or false
    if GodModeConnection then
        pcall(function() GodModeConnection:Disconnect() end)
        GodModeConnection = nil
    end
    if GodModeEnabled then
        GodModeConnection = RunService.Heartbeat:Connect(function()
            if not Alive() then return end
            local char = Player.Character
            if not char then return end
            local hum = char:FindFirstChildOfClass("Humanoid")
            if not hum then return end
            pcall(function()
                if hum.Health < hum.MaxHealth then
                    hum.Health = hum.MaxHealth
                end
                hum:SetStateEnabled(Enum.HumanoidStateType.Dead, false)
                hum:SetStateEnabled(Enum.HumanoidStateType.FallingDown, false)
                hum:SetStateEnabled(Enum.HumanoidStateType.Ragdoll, false)
                if hum.Health <= 0 then
                    hum.Health = hum.MaxHealth
                end
            end)
        end)
        Log("GodMode OVERPOWERED ativado")
        Notify({Title = "GodMode", Content = "Modo deus OVERPOWERED ativo (cliente).", Duration = 3})
    else
        Log("GodMode desativado")
        Notify({Title = "GodMode", Content = "Desativado.", Duration = 2})
    end
end

-- Fly OVERPOWERED
local function CleanupFly()
    if FlyBV then pcall(function() FlyBV:Destroy() end) FlyBV = nil end
    if FlyBG then pcall(function() FlyBG:Destroy() end) FlyBG = nil end
    if FlyConnection then pcall(function() FlyConnection:Disconnect() end) FlyConnection = nil end
    local char = Player.Character
    local hum = char and char:FindFirstChildOfClass("Humanoid")
    if hum then
        pcall(function() hum.PlatformStand = false end)
    end
end

local function SetFly(enabled)
    FlyEnabled = enabled and true or false
    CleanupFly()
    if not FlyEnabled then
        Log("Fly desativado")
        Notify({Title = "Fly", Content = "Desativado.", Duration = 2})
        return
    end

    local char = Player.Character
    local hrp = char and char:FindFirstChild("HumanoidRootPart")
    local hum = char and char:FindFirstChildOfClass("Humanoid")
    if not hrp or not hum then
        Log("Fly falhou: personagem indisponivel")
        FlyEnabled = false
        return
    end

    pcall(function()
        hum.PlatformStand = true
        FlyBV = Instance.new("BodyVelocity")
        FlyBV.Name = "JovizeiraFlyBV"
        FlyBV.MaxForce = Vector3.new(9e9, 9e9, 9e9)
        FlyBV.Velocity = Vector3.zero
        FlyBV.P = 1250
        FlyBV.Parent = hrp

        FlyBG = Instance.new("BodyGyro")
        FlyBG.Name = "JovizeiraFlyBG"
        FlyBG.MaxTorque = Vector3.new(9e9, 9e9, 9e9)
        FlyBG.P = 3000
        FlyBG.D = 500
        FlyBG.Parent = hrp
    end)

    local speed = 90
    FlyConnection = RunService.RenderStepped:Connect(function()
        if not Alive() or not FlyEnabled then return end
        local cam = Workspace.CurrentCamera
        local c = Player.Character
        local root = c and c:FindFirstChild("HumanoidRootPart")
        local humanoid = c and c:FindFirstChildOfClass("Humanoid")
        if not root or not humanoid or not FlyBV or not FlyBG or not cam then return end

        pcall(function()
            humanoid.PlatformStand = true
            local dir = Vector3.zero
            local look = cam.CFrame.LookVector
            local right = cam.CFrame.RightVector

            if UserInputService:IsKeyDown(Enum.KeyCode.W) then dir = dir + look end
            if UserInputService:IsKeyDown(Enum.KeyCode.S) then dir = dir - look end
            if UserInputService:IsKeyDown(Enum.KeyCode.A) then dir = dir - right end
            if UserInputService:IsKeyDown(Enum.KeyCode.D) then dir = dir + right end
            if UserInputService:IsKeyDown(Enum.KeyCode.Space) then dir = dir + Vector3.new(0, 1, 0) end
            if UserInputService:IsKeyDown(Enum.KeyCode.LeftControl) or UserInputService:IsKeyDown(Enum.KeyCode.LeftShift) then
                dir = dir - Vector3.new(0, 1, 0)
            end

            if dir.Magnitude > 0 then
                dir = dir.Unit * speed
            end
            FlyBV.Velocity = dir
            FlyBG.CFrame = CFrame.new(root.Position, root.Position + look)
        end)
    end)

    Log("Fly OVERPOWERED ativado (WASD + Space/Ctrl)")
    Notify({Title = "Fly", Content = "Fly ativo. WASD + Space/Ctrl.", Duration = 4})
end

-- Noclip
local function SetNoclip(enabled)
    NoclipEnabled = enabled and true or false
    if NoclipConnection then
        pcall(function() NoclipConnection:Disconnect() end)
        NoclipConnection = nil
    end
    if NoclipEnabled then
        NoclipConnection = RunService.Stepped:Connect(function()
            if not Alive() then return end
            local char = Player.Character
            if not char then return end
            for _, part in ipairs(char:GetDescendants()) do
                if part:IsA("BasePart") then
                    pcall(function() part.CanCollide = false end)
                end
            end
        end)
        Log("Noclip ativado")
        Notify({Title = "Noclip", Content = "Ativado.", Duration = 2})
    else
        Log("Noclip desativado")
        Notify({Title = "Noclip", Content = "Desativado.", Duration = 2})
    end
end

-- Scanner NDS + OP helpers
local KEYWORDS = {
    GEAR = {"apple", "heal", "health", "medkit", "gear", "tool", "balloon",
        "coil", "gravity", "speed", "trowel", "bomb", "rocket", "item", "pizza", "sandwich"},
    VEHICLES = {"car", "vehicle", "truck", "boat", "bus", "plane",
        "helicopter", "kart", "jeep", "van", "seat", "vehicleseat"},
    DISASTERS = {"tsunami", "wave", "tornado", "earthquake", "lightning",
        "thunder", "flood", "volcano", "meteor", "sandstorm", "avalanche",
        "blizzard", "fire", "acid", "virus", "disaster"},
}

local disasterNames = {
    "Tsunami", "Flood", "Volcano", "Tornado", "Sandstorm",
    "Earthquake", "Avalanche", "Virus", "Fire", "Meteor",
    "Thunder / Lightning", "Acid Rain", "Blizzard",
}

local logs = {}
local lastScan = {}
local MAX_DESCENDANTS = 8000
local MAX_VISIBLE_RESULTS = 80

Log = function(message)
    local stamp = os.date("%H:%M:%S")
    table.insert(logs, 1, "[" .. stamp .. "] " .. tostring(message))
    while #logs > 100 do table.remove(logs) end
end

local function GetPath(obj)
    local ok, path = pcall(function() return obj:GetFullName() end)
    return ok and path or (obj and obj.Name or "?")
end

local function ContainsAny(text, category)
    text = string.lower(tostring(text or ""))
    for _, word in ipairs(KEYWORDS[category] or {}) do
        if string.find(text, word, 1, true) then return true end
    end
    return false
end

local function GetRoots()
    local roots = {
        Workspace,
        ReplicatedStorage,
        Player:FindFirstChildOfClass("Backpack"),
        Player.Character,
        PlayerGui,
    }
    return roots
end

local function GetObjectPosition(obj)
    if obj:IsA("BasePart") then
        return tostring(obj.Position)
    end
    if obj:IsA("Model") then
        local part = obj.PrimaryPart or obj:FindFirstChildWhichIsA("BasePart", true)
        if part then return tostring(part.Position) end
    end
    return nil
end

local function Scan(category, query)
    category = category or "ALL"
    query = string.lower(tostring(query or ""))
    local found, seen, examined = {}, {}, 0

    if category == "PLAYERS" then
        for _, target in ipairs(Players:GetPlayers()) do
            local searchable = string.lower(target.Name .. " " .. target.DisplayName)
            if query == "" or string.find(searchable, query, 1, true) then
                table.insert(found, {
                    name = target.DisplayName .. " (@" .. target.Name .. ")",
                    class = "Player",
                    path = "Players." .. target.Name,
                    detail = "Jogador conectado",
                    instance = target,
                })
            end
        end
    else
        for _, root in ipairs(GetRoots()) do
            if root then
                local descendants = root:GetDescendants()
                for _, obj in ipairs(descendants) do
                    if examined >= MAX_DESCENDANTS then break end
                    examined = examined + 1

                    if not seen[obj] then
                        seen[obj] = true
                        local name = obj.Name or ""
                        local className = obj.ClassName or ""
                        local searchText = string.lower(name .. " " .. className .. " " .. GetPath(obj))
                        local matched = false

                        if category == "ALL" then
                            matched = query == "" or string.find(searchText, query, 1, true) ~= nil
                        elseif category == "GEAR" then
                            matched = obj:IsA("Tool") or ContainsAny(name, "GEAR")
                        elseif category == "VEHICLES" then
                            matched = ContainsAny(name, "VEHICLES")
                                or (obj:IsA("Model") and ContainsAny(GetPath(obj), "VEHICLES"))
                                or obj:IsA("VehicleSeat")
                                or (obj:IsA("Seat") and ContainsAny(name, "VEHICLES"))
                        elseif category == "DISASTERS" then
                            matched = ContainsAny(name, "DISASTERS")
                        elseif category == "UNANCHORED" then
                            matched = obj:IsA("BasePart") and not obj.Anchored
                        elseif category == "REMOTES" then
                            matched = obj:IsA("RemoteEvent") or obj:IsA("RemoteFunction")
                        end

                        if matched and query ~= "" and category ~= "ALL" then
                            matched = string.find(searchText, query, 1, true) ~= nil
                        end

                        if matched then
                            local detail = className
                            if obj:IsA("BasePart") then
                                detail = detail .. " | Anchored=" .. tostring(obj.Anchored)
                            end
                            local pos = GetObjectPosition(obj)
                            if pos then detail = detail .. " | Pos=" .. pos end
                            table.insert(found, {
                                name = name,
                                class = className,
                                path = GetPath(obj),
                                detail = detail,
                                instance = obj,
                            })
                        end
                    end
                end
            end
        end
    end

    lastScan[category] = found
    Log(string.format("Scanner %s: %d resultado(s), %d objetos examinados.",
        category, #found, examined))
    return found, examined
end

local function Summarize(found, examined)
    local lines = {}
    local count = math.min(#found, MAX_VISIBLE_RESULTS)
    for i = 1, count do
        local item = found[i]
        lines[#lines + 1] = string.format("%02d. %s | %s\n%s",
            i, item.name, item.detail, item.path)
    end
    if #found > count then
        lines[#lines + 1] = string.format("... mais %d resultado(s) oculto(s).", #found - count)
    end
    if #lines == 0 then lines[1] = "Nenhum resultado encontrado nesta area do cliente." end
    return string.format("Encontrados: %d | Examinados: %d\n\n%s",
        #found, examined or 0, table.concat(lines, "\n\n"))
end

local function GetRootPart()
    local char = Player.Character
    return char and char:FindFirstChild("HumanoidRootPart")
end

local function GetTargetPart(obj)
    if not obj or not obj.Parent then return nil end
    if obj:IsA("BasePart") then return obj end
    if obj:IsA("Tool") then
        return obj:FindFirstChild("Handle") or obj:FindFirstChildWhichIsA("BasePart", true)
    end
    if obj:IsA("Model") then
        return obj.PrimaryPart or obj:FindFirstChildWhichIsA("BasePart", true)
    end
    return obj:FindFirstChildWhichIsA("BasePart", true)
end

local function FindNearestResult(category)
    local root = GetRootPart()
    if not root then return nil end
    local best, bestDistance
    for _, item in ipairs(lastScan[category] or {}) do
        local obj = item.instance
        if obj and obj:IsDescendantOf(Workspace) then
            local part = GetTargetPart(obj)
            if part then
                local distance = (root.Position - part.Position).Magnitude
                if not bestDistance or distance < bestDistance then
                    best, bestDistance = {object = obj, part = part}, distance
                end
            end
        end
    end
    return best, bestDistance
end

local function WalkToTarget(target, label)
    local char = Player.Character
    local hum = char and char:FindFirstChildOfClass("Humanoid")
    if not hum or not target or not target.part or not target.part.Parent then
        return false, "Nenhum alvo fisico valido. Rode o scanner novamente."
    end
    hum:MoveTo(target.part.Position)
    Log("Aproximacao normal iniciada: " .. tostring(label or target.object.Name))
    return true, "Indo ate " .. tostring(label or target.object.Name) .. ". A interacao/coleta depende do jogo."
end

local function EquipFirstOwnedTool()
    local char = Player.Character
    local hum = char and char:FindFirstChildOfClass("Humanoid")
    local backpack = Player:FindFirstChildOfClass("Backpack")
    if not hum or not backpack then return false, "Personagem ou mochila indisponivel." end
    for _, tool in ipairs(backpack:GetChildren()) do
        if tool:IsA("Tool") then
            local ok = pcall(function() hum:EquipTool(tool) end)
            if ok then
                Log("Tool equipada da mochila: " .. tool.Name)
                return true, "Equipando: " .. tool.Name
            end
        end
    end
    return false, "Nenhuma Tool disponivel na mochila. Use o scanner para procurar no mapa."
end

-- ========== FUNCOES OVERPOWERED ==========

-- Puxa TODAS as Tools (Workspace + ReplicatedStorage + nilinstances se disponivel)
local function PullAllTools()
    local count = 0
    local backpack = Player:FindFirstChildOfClass("Backpack")
    if not backpack then
        return 0, "Backpack indisponivel"
    end

    local function tryParent(tool)
        if tool and tool:IsA("Tool") and tool.Parent ~= backpack and tool.Parent ~= Player.Character then
            local ok = pcall(function()
                tool.Parent = backpack
            end)
            if ok then
                count = count + 1
            end
        end
    end

    for _, root in ipairs(GetRoots()) do
        if root then
            for _, obj in ipairs(root:GetDescendants()) do
                tryParent(obj)
            end
        end
    end

    -- Delta / executors: instancias "escondidas" (nil parent)
    if type(getnilinstances) == "function" then
        local ok, list = pcall(getnilinstances)
        if ok and type(list) == "table" then
            for _, obj in pairs(list) do
                if typeof(obj) == "Instance" then
                    tryParent(obj)
                end
            end
        end
    end

    Log("PullAllTools: " .. count .. " tool(s) puxada(s) para a mochila")
    return count, count .. " Tool(s) movida(s) para a Backpack (cliente)."
end

-- Puxa a Tool mais proxima (forca Parent)
local function PullNearestTool()
    if not lastScan["GEAR"] or #lastScan["GEAR"] == 0 then
        Scan("GEAR", "")
    end
    local target = FindNearestResult("GEAR")
    if not target or not target.object then
        return false, "Nenhuma Tool fisica encontrada. Rode o scanner Gear."
    end
    local backpack = Player:FindFirstChildOfClass("Backpack")
    if not backpack then return false, "Backpack indisponivel" end
    local ok = pcall(function()
        target.object.Parent = backpack
    end)
    if ok then
        Log("Tool puxada: " .. target.object.Name)
        return true, "Puxada: " .. target.object.Name
    end
    return false, "Falha ao puxar (servidor pode bloquear Parent)."
end

-- Traz veiculo mais proximo ate o jogador (CFrame)
local function BringNearestVehicle()
    if not lastScan["VEHICLES"] or #lastScan["VEHICLES"] == 0 then
        Scan("VEHICLES", "")
    end
    local target = FindNearestResult("VEHICLES")
    local root = GetRootPart()
    if not target or not target.part or not root then
        return false, "Nenhum veiculo localizado. Rode o scanner Veiculos."
    end

    local dest = root.CFrame * CFrame.new(0, 3, -12)
    local ok = pcall(function()
        local obj = target.object
        if obj:IsA("Model") then
            if obj.PrimaryPart then
                obj:SetPrimaryPartCFrame(dest)
            else
                local pp = obj:FindFirstChildWhichIsA("BasePart", true)
                if pp then
                    local offset = dest.Position - pp.Position
                    for _, p in ipairs(obj:GetDescendants()) do
                        if p:IsA("BasePart") then
                            p.CFrame = p.CFrame + offset
                        end
                    end
                end
            end
        elseif obj:IsA("BasePart") then
            obj.CFrame = dest
        end
    end)

    if ok then
        Log("Veiculo trazido: " .. tostring(target.object.Name))
        return true, "Veiculo trazido perto de voce: " .. tostring(target.object.Name)
    end
    return false, "Falha ao mover veiculo (ownership/server)."
end

-- Fling em todos os outros jogadores (velocity alta)
local function FlingAllPlayers()
    local count = 0
    local myRoot = GetRootPart()
    for _, plr in ipairs(Players:GetPlayers()) do
        if plr ~= Player and plr.Character then
            local hrp = plr.Character:FindFirstChild("HumanoidRootPart")
            if hrp then
                local ok = pcall(function()
                    local dir = Vector3.new(
                        math.random(-100, 100),
                        math.random(80, 200),
                        math.random(-100, 100)
                    )
                    if myRoot then
                        dir = (hrp.Position - myRoot.Position).Unit * FlingPower + Vector3.new(0, 120, 0)
                    end
                    hrp.AssemblyLinearVelocity = dir * (FlingPower / 50)
                    hrp.AssemblyAngularVelocity = Vector3.new(
                        math.random(-40, 40),
                        math.random(-40, 40),
                        math.random(-40, 40)
                    )
                end)
                if ok then count = count + 1 end
            end
        end
    end
    Log("FlingAll: " .. count .. " jogador(es) flingados (cliente)")
    return count, "Fling aplicado em " .. count .. " jogador(es). Efeito depende de network ownership."
end

-- Puxa partes unanchored e aplica velocity destrutiva (mata geral via fisica)
local function FlingUnanchoredParts()
    local count = 0
    local myRoot = GetRootPart()
    if not myRoot then return 0, "Sem HumanoidRootPart" end

    for _, obj in ipairs(Workspace:GetDescendants()) do
        if obj:IsA("BasePart") and not obj.Anchored and obj.Parent and not obj:IsDescendantOf(Player.Character) then
            local ok = pcall(function()
                local dir = (obj.Position - myRoot.Position)
                if dir.Magnitude < 1 then dir = Vector3.new(0, 1, 0) end
                obj.AssemblyLinearVelocity = dir.Unit * 250 + Vector3.new(0, 180, 0)
                obj.AssemblyAngularVelocity = Vector3.new(90, 90, 90)
            end)
            if ok then count = count + 1 end
        end
    end
    Log("FlingUnanchored: " .. count .. " parte(s)")
    return count, count .. " partes unanchored aceleradas."
end

-- Tentativa de "criar" desastre: procura remotes com nome relacionado e FireServer
-- + tenta localizar partes de desastre e forcar comportamento local
local function TryCreateOrTriggerDisaster(name)
    name = string.lower(tostring(name or "tsunami"))
    local fired = 0
    local parts = 0

    -- 1) Remotes
    local remotes, _ = Scan("REMOTES", name)
    for _, item in ipairs(remotes) do
        local r = item.instance
        if r and (r:IsA("RemoteEvent") or r:IsA("RemoteFunction")) then
            pcall(function()
                if r:IsA("RemoteEvent") then
                    r:FireServer(name)
                    r:FireServer()
                    r:FireServer(name, true)
                    r:FireServer({Name = name})
                end
            end)
            fired = fired + 1
        end
    end

    -- 2) Qualquer remote generico de disaster
    local allRemotes, _ = Scan("REMOTES", "")
    for _, item in ipairs(allRemotes) do
        local r = item.instance
        local rn = string.lower(r.Name or "")
        if r and r:IsA("RemoteEvent") and (string.find(rn, "disaster", 1, true) or string.find(rn, "event", 1, true) or string.find(rn, "round", 1, true)) then
            pcall(function()
                r:FireServer(name)
                r:FireServer()
            end)
            fired = fired + 1
        end
    end

    -- 3) Partes locais de desastre: forca velocity / unanchor para efeito visual local
    for _, obj in ipairs(Workspace:GetDescendants()) do
        local n = string.lower(obj.Name or "")
        if obj:IsA("BasePart") and (string.find(n, name, 1, true) or ContainsAny(n, "DISASTERS")) then
            pcall(function()
                obj.Anchored = false
                obj.AssemblyLinearVelocity = Vector3.new(0, 50, math.random(-80, 80))
            end)
            parts = parts + 1
        end
    end

    local msg = string.format("Tentativa '%s': %d remote(s) FireServer + %d parte(s) locais. Servidor decide se cria de verdade.", name, fired, parts)
    Log(msg)
    return fired + parts, msg
end

-- Limpa / neutraliza partes de desastre (melhor esforco cliente)
local function ClearDisasterParts()
    local count = 0
    for _, obj in ipairs(Workspace:GetDescendants()) do
        local n = string.lower(obj.Name or "")
        if obj:IsA("BasePart") and ContainsAny(n, "DISASTERS") then
            pcall(function()
                obj.AssemblyLinearVelocity = Vector3.zero
                obj.AssemblyAngularVelocity = Vector3.zero
                obj.Anchored = true
                -- Destroy local (pode nao replicar)
                if obj.Name ~= "Terrain" then
                    obj:Destroy()
                end
            end)
            count = count + 1
        end
    end
    Log("ClearDisasterParts: " .. count)
    return count, count .. " parte(s) de desastre neutralizadas localmente."
end

-- Auto collect tools loop
local function SetAutoCollectTools(enabled)
    AutoCollectTools = enabled and true or false
    if AutoCollectConnection then
        pcall(function() AutoCollectConnection:Disconnect() end)
        AutoCollectConnection = nil
    end
    if AutoCollectTools then
        AutoCollectConnection = RunService.Heartbeat:Connect(function()
            if not Alive() then return end
            -- leve: so a cada ~1s efetivo via throttle interno simples
            if not _G._JoviLastCollect or (tickFn() - _G._JoviLastCollect) > 1.2 then
                _G._JoviLastCollect = tickFn()
                PullAllTools()
            end
        end)
        Log("AutoCollect Tools ON")
        Notify({Title = "Auto Tools", Content = "Coleta automatica de Tools ativada.", Duration = 3})
    else
        Log("AutoCollect Tools OFF")
        Notify({Title = "Auto Tools", Content = "Desativado.", Duration = 2})
    end
end

-- [5] Janela principal NDS
local MainWindow
local KeyWindow
local KeyShowing = false
local Connections = {}
local Expiring = false

local function DisconnectAll()
    for _, connection in ipairs(Connections) do
        pcall(function() connection:Disconnect() end)
    end
    table.clear(Connections)
    if GodModeConnection then pcall(function() GodModeConnection:Disconnect() end) GodModeConnection = nil end
    if FlyConnection then pcall(function() FlyConnection:Disconnect() end) FlyConnection = nil end
    if NoclipConnection then pcall(function() NoclipConnection:Disconnect() end) NoclipConnection = nil end
    if AntiFlingConnection then pcall(function() AntiFlingConnection:Disconnect() end) AntiFlingConnection = nil end
    if AutoCollectConnection then pcall(function() AutoCollectConnection:Disconnect() end) AutoCollectConnection = nil end
    CleanupFly()
end

local function BuildHub()
    TimerStop = false
    MainWindow = WindUI:CreateWindow({
        Title = "JOVIZEIRA AI",
        Author = "NEXUS base | NDS OVERPOWERED v6",
        Folder = "JovizeiraAI",
        Size = FitSize(590, 460),
        Transparent = true,
        Theme = "Dark",
        SideBarWidth = IS_MOBILE and 135 or 155,
        HasOutline = false,
        Resizable = true,
    })
    ApplyJovizeiraBackground()

    AddTag(MainWindow, {Title = "JOVIZEIRA AI", Color = Color3.fromRGB(80, 165, 255), Radius = 6})
    AddTag(MainWindow, {Title = "NDS OVERPOWERED", Color = Color3.fromRGB(255, 90, 90), Radius = 6})

    local StatusTab = AddTab(MainWindow, {Title = "Inicio", Border = true})
    AddSection(StatusTab, {Title = "Painel"})
    local statusParagraph = AddParagraph(StatusTab, {
        Title = "JOVIZEIRA AI v6",
        Desc = "Natural Disaster Survival\nGodMode + Fly + Fling + Pull Tools/Vehicles prontos.",
    })
    AddButton(StatusTab, {
        Title = "Atualizar status",
        Desc = "Atualiza vida, rodada, FPS e ping.",
        Callback = function()
            local char = Player.Character
            local hum = char and char:FindFirstChildOfClass("Humanoid")
            local hp = hum and string.format("%.0f / %.0f", hum.Health, hum.MaxHealth) or "Indisponivel"
            local roundState = "Nao identificado"
            pcall(function()
                local state = ReplicatedStorage:FindFirstChild("State Replicators")
                local round = state and state:FindFirstChild("Round")
                if round then roundState = tostring(round:GetAttribute("Round_State") or "Sem atributo") end
            end)
            local ping = 0
            pcall(function()
                ping = math.floor(Stats.Network.ServerStatsItem["Data Ping"]:GetValue())
            end)
            SetParagraph(statusParagraph, "Status do jogador",
                "Vida: " .. hp .. "\nRodada: " .. roundState ..
                "\nPing: " .. ping .. " ms\nFPS: " .. math.floor(1 / math.max(RunService.Heartbeat:Wait(), 0.001)) ..
                "\nGod: " .. (GodModeEnabled and "ON" or "OFF") ..
                " | Fly: " .. (FlyEnabled and "ON" or "OFF"))
        end,
    })

    -- ========== ABA OVERPOWERED ==========
    local OPTab = AddTab(MainWindow, {Title = "OVERPOWERED", Border = true})
    AddSection(OPTab, {Title = "Movimento e imortalidade"})
    local opStatus = AddParagraph(OPTab, {
        Title = "Status OP",
        Desc = "GodMode OFF | Fly OFF | Noclip OFF | AutoTools OFF",
    })

    local function RefreshOPStatus()
        SetParagraph(opStatus, "Status OP",
            "GodMode: " .. (GodModeEnabled and "ON" or "OFF") ..
            "\nFly: " .. (FlyEnabled and "ON" or "OFF") ..
            "\nNoclip: " .. (NoclipEnabled and "ON" or "OFF") ..
            "\nAutoCollect Tools: " .. (AutoCollectTools and "ON" or "OFF") ..
            "\nAnti-fling: " .. (AntiFlingEnabled and "ON" or "OFF"))
    end

    AddButton(OPTab, {
        Title = "GodMode OVERPOWERED (toggle)",
        Desc = "Trava Health no maximo + bloqueia estados de morte/ragdoll (cliente).",
        Callback = function()
            SetGodMode(not GodModeEnabled)
            RefreshOPStatus()
        end,
    })
    AddButton(OPTab, {
        Title = "Fly OVERPOWERED (toggle)",
        Desc = "WASD + Space sobe + Ctrl/Shift desce. BodyVelocity + Gyro.",
        Callback = function()
            SetFly(not FlyEnabled)
            RefreshOPStatus()
        end,
    })
    AddButton(OPTab, {
        Title = "Noclip (toggle)",
        Desc = "CanCollide = false em todas as partes do personagem.",
        Callback = function()
            SetNoclip(not NoclipEnabled)
            RefreshOPStatus()
        end,
    })
    AddButton(OPTab, {
        Title = "Anti-fling local (toggle)",
        Desc = "Zera velocity extrema no seu proprio personagem.",
        Callback = function()
            SetAntiFling(not AntiFlingEnabled)
            RefreshOPStatus()
        end,
    })

    AddSection(OPTab, {Title = "Fling e destruicao"})
    AddButton(OPTab, {
        Title = "FLING ALL PLAYERS",
        Desc = "Aplica velocity alta em todos os outros HumanoidRootPart.",
        Callback = function()
            local n, msg = FlingAllPlayers()
            SetParagraph(opStatus, "Fling", msg)
            Notify({Title = "Fling", Content = msg, Duration = 4})
        end,
    })
    AddButton(OPTab, {
        Title = "Fling partes UNANCHORED",
        Desc = "Acelera todas as partes soltas do mapa (pode matar por fisica).",
        Callback = function()
            local n, msg = FlingUnanchoredParts()
            SetParagraph(opStatus, "Fling Unanchored", msg)
            Notify({Title = "Fling Parts", Content = msg, Duration = 4})
        end,
    })

    AddSection(OPTab, {Title = "Pull Tools / Vehicles"})
    AddButton(OPTab, {
        Title = "PUXAR TODAS AS TOOLS",
        Desc = "Move Tools de Workspace/RS/nilinstances para sua Backpack.",
        Callback = function()
            local n, msg = PullAllTools()
            SetParagraph(opStatus, "Pull Tools", msg)
            Notify({Title = "Tools", Content = msg, Duration = 4})
        end,
    })
    AddButton(OPTab, {
        Title = "Puxar Tool mais proxima",
        Desc = "Forca Parent da Tool fisica mais perto.",
        Callback = function()
            local ok, msg = PullNearestTool()
            SetParagraph(opStatus, "Pull Nearest", msg)
            Notify({Title = "Tool", Content = msg, Duration = 3})
        end,
    })
    AddButton(OPTab, {
        Title = "TRAZER CARRO / VEICULO mais proximo",
        Desc = "CFrame do veiculo ate voce (ownership pode limitar).",
        Callback = function()
            local ok, msg = BringNearestVehicle()
            SetParagraph(opStatus, "Bring Vehicle", msg)
            Notify({Title = "Vehicle", Content = msg, Duration = 4})
        end,
    })
    AddButton(OPTab, {
        Title = "Auto Collect Tools (toggle)",
        Desc = "A cada ~1.2s tenta puxar todas as Tools novamente.",
        Callback = function()
            SetAutoCollectTools(not AutoCollectTools)
            RefreshOPStatus()
        end,
    })

    AddSection(OPTab, {Title = "Desastres (melhor esforco)"})
    local disasterInput = "tsunami"
    AddInput(OPTab, {
        Title = "Nome do desastre / tool",
        Placeholder = "tsunami, tornado, wave, apple...",
        Value = "tsunami",
        Callback = function(v) disasterInput = tostring(v or "tsunami") end,
    })
    AddButton(OPTab, {
        Title = "TENTAR CRIAR / ATIVAR DESASTRE",
        Desc = "FireServer em remotes com nome parecido + forca partes locais. Servidor decide.",
        Callback = function()
            local n, msg = TryCreateOrTriggerDisaster(disasterInput)
            SetParagraph(opStatus, "Disaster try", msg)
            Notify({Title = "Disaster", Content = msg, Duration = 5})
        end,
    })
    AddButton(OPTab, {
        Title = "Limpar partes de desastre (local)",
        Desc = "Anchora / zera velocity / Destroy local em partes com nome de desastre.",
        Callback = function()
            local n, msg = ClearDisasterParts()
            SetParagraph(opStatus, "Clear Disaster", msg)
            Notify({Title = "Clear", Content = msg, Duration = 4})
        end,
    })

    -- Scanners originais mantidos + acoes OP
    local function AddScannerTab(tabName, category, description)
        local tab = AddTab(MainWindow, {Title = tabName, Border = true})
        AddSection(tab, {Title = description})
        local output = AddParagraph(tab, {Title = "Resultados", Desc = "Toque em Atualizar para pesquisar."})
        local queryValue = ""
        AddInput(tab, {
            Title = "Filtro opcional",
            Desc = "Filtra por nome, classe ou caminho.",
            Value = "",
            Placeholder = "Ex.: apple, car, tsunami",
            Callback = function(value) queryValue = tostring(value or "") end,
        })
        AddButton(tab, {
            Title = "Executar scanner",
            Desc = "Leitura dos objetos replicados ao cliente.",
            Callback = function()
                local found, examined = Scan(category, queryValue)
                SetParagraph(output, "Resultados (" .. #found .. ")", Summarize(found, examined))
                Notify({Title = "JOVIZEIRA Scanner", Content = #found .. " resultado(s) em " .. tabName, Duration = 3})
            end,
        })
        AddButton(tab, {
            Title = "Limpar filtro",
            Callback = function()
                queryValue = ""
                local found, examined = Scan(category, "")
                SetParagraph(output, "Resultados (" .. #found .. ")", Summarize(found, examined))
            end,
        })
        if category == "GEAR" then
            AddButton(tab, {
                Title = "Ir ate a Tool mais proxima",
                Desc = "Caminha ate a ferramenta fisica mais proxima.",
                Callback = function()
                    local target = FindNearestResult("GEAR")
                    local ok, message = WalkToTarget(target, target and target.object.Name)
                    SetParagraph(output, ok and "Assistencia de coleta" or "Nenhum alvo utilizavel", message)
                    Notify({Title = "JOVIZEIRA AI", Content = message, Duration = 4})
                end,
            })
            AddButton(tab, {
                Title = "PUXAR Tool mais proxima (OP)",
                Desc = "Forca Parent para sua Backpack.",
                Callback = function()
                    local ok, message = PullNearestTool()
                    SetParagraph(output, ok and "Pull OP" or "Falha", message)
                    Notify({Title = "Pull", Content = message, Duration = 3})
                end,
            })
            AddButton(tab, {
                Title = "PUXAR TODAS as Tools (OP)",
                Callback = function()
                    local n, message = PullAllTools()
                    SetParagraph(output, "Pull All", message)
                    Notify({Title = "Pull All", Content = message, Duration = 4})
                end,
            })
            AddButton(tab, {
                Title = "Equipar Tool da mochila",
                Desc = "Equipa uma ferramenta que ja pertence ao seu inventario.",
                Callback = function()
                    local ok, message = EquipFirstOwnedTool()
                    SetParagraph(output, ok and "Inventario" or "Sem ferramentas", message)
                    Notify({Title = "JOVIZEIRA AI", Content = message, Duration = 4})
                end,
            })
        elseif category == "VEHICLES" then
            AddButton(tab, {
                Title = "Ir ate o carro mais proximo",
                Desc = "Caminha ate o veiculo.",
                Callback = function()
                    local target = FindNearestResult("VEHICLES")
                    local ok, message = WalkToTarget(target, target and target.object.Name)
                    SetParagraph(output, ok and "Aproximando do veiculo" or "Veiculo nao localizado", message)
                    Notify({Title = "JOVIZEIRA AI", Content = message, Duration = 4})
                end,
            })
            AddButton(tab, {
                Title = "TRAZER veiculo ate mim (OP)",
                Desc = "CFrame do modelo/parte ate o seu personagem.",
                Callback = function()
                    local ok, message = BringNearestVehicle()
                    SetParagraph(output, ok and "Bring OP" or "Falha", message)
                    Notify({Title = "Vehicle", Content = message, Duration = 4})
                end,
            })
        elseif category == "DISASTERS" then
            AddButton(tab, {
                Title = "Tentar ATIVAR desastre filtrado (OP)",
                Desc = "FireServer em remotes + forca partes locais.",
                Callback = function()
                    local n, message = TryCreateOrTriggerDisaster(queryValue ~= "" and queryValue or "tsunami")
                    SetParagraph(output, "Try Create", message)
                    Notify({Title = "Disaster", Content = message, Duration = 5})
                end,
            })
            AddButton(tab, {
                Title = "Limpar partes de desastre (local)",
                Callback = function()
                    local n, message = ClearDisasterParts()
                    SetParagraph(output, "Clear", message)
                    Notify({Title = "Clear", Content = message, Duration = 4})
                end,
            })
        end
        return tab
    end

    AddScannerTab("Gear / Cura", "GEAR", "Ferramentas, itens e possiveis itens de cura + PULL OP")
    AddScannerTab("Veiculos", "VEHICLES", "Modelos e nomes de veiculos + BRING OP")
    AddScannerTab("Desastres", "DISASTERS", "Nomes e objetos de desastres + TRY CREATE / CLEAR")
    AddScannerTab("Objetos", "UNANCHORED", "Partes fisicas nao ancoradas")
    AddScannerTab("Remotes", "REMOTES", "Inventario de remotes (Fire so via aba OP)")

    local PlayerTab = AddTab(MainWindow, {Title = "Jogadores", Border = true})
    AddSection(PlayerTab, {Title = "Localizador de jogadores"})
    local playerOutput = AddParagraph(PlayerTab, {Title = "Jogadores", Desc = "Pesquise por username ou DisplayName."})
    local playerQuery = ""
    AddInput(PlayerTab, {
        Title = "Nome / apelido",
        Placeholder = "Digite parte do nome",
        Callback = function(value) playerQuery = tostring(value or "") end,
    })
    AddButton(PlayerTab, {
        Title = "Procurar jogador",
        Callback = function()
            local found, examined = Scan("PLAYERS", playerQuery)
            SetParagraph(playerOutput, "Jogadores encontrados: " .. #found, Summarize(found, examined))
        end,
    })
    AddButton(PlayerTab, {
        Title = "FLING no jogador filtrado (OP)",
        Desc = "Aplica velocity alta no(s) jogador(es) que baterem no filtro.",
        Callback = function()
            local found = Scan("PLAYERS", playerQuery)
            local count = 0
            for _, item in ipairs(found) do
                local plr = item.instance
                if plr and plr:IsA("Player") and plr ~= Player and plr.Character then
                    local hrp = plr.Character:FindFirstChild("HumanoidRootPart")
                    if hrp then
                        pcall(function()
                            hrp.AssemblyLinearVelocity = Vector3.new(math.random(-200,200), 300, math.random(-200,200))
                        end)
                        count = count + 1
                    end
                end
            end
            SetParagraph(playerOutput, "Fling", count .. " jogador(es) flingados.")
            Notify({Title = "Fling", Content = count .. " alvo(s)", Duration = 3})
        end,
    })

    local RadarTab = AddTab(MainWindow, {Title = "Radar", Border = true})
    AddSection(RadarTab, {Title = "Radar de desastres"})
    local radarOutput = AddParagraph(RadarTab, {
        Title = "Desastres conhecidos",
        Desc = table.concat(disasterNames, "\n") ..
            "\n\nA lista representa tipos conhecidos; um nome encontrado nao confirma desastre ativo.",
    })
    AddButton(RadarTab, {
        Title = "Verificar objetos de desastre",
        Callback = function()
            local found, examined = Scan("DISASTERS", "")
            SetParagraph(radarOutput, "Radar: " .. #found .. " correspondencia(s)",
                Summarize(found, examined))
        end,
    })

    local CommandTab = AddTab(MainWindow, {Title = "Comandos", Border = true})
    AddSection(CommandTab, {Title = "Interpretador em portugues (OP)"})
    local commandOutput = AddParagraph(CommandTab, {
        Title = "Terminal",
        Desc = "Exemplos:\nprocure uma maca | puxa tools | traz carro | fling all\ngod | fly | cria tsunami | limpa desastre",
    })
    local commandText = ""
    AddInput(CommandTab, {
        Title = "Digite seu comando",
        Placeholder = "Ex.: puxa tools | cria tsunami | fling all",
        Callback = function(value) commandText = tostring(value or "") end,
    })
    AddButton(CommandTab, {
        Title = "Executar comando",
        Callback = function()
            local command = string.lower(commandText)

            if command:find("god", 1, true) or command:find("imortal", 1, true) then
                SetGodMode(not GodModeEnabled)
                SetParagraph(commandOutput, "GodMode", GodModeEnabled and "ATIVADO" or "DESATIVADO")
                return
            elseif command:find("fly", 1, true) or command:find("voar", 1, true) then
                SetFly(not FlyEnabled)
                SetParagraph(commandOutput, "Fly", FlyEnabled and "ATIVADO" or "DESATIVADO")
                return
            elseif command:find("noclip", 1, true) then
                SetNoclip(not NoclipEnabled)
                SetParagraph(commandOutput, "Noclip", NoclipEnabled and "ATIVADO" or "DESATIVADO")
                return
            elseif command:find("fling", 1, true) then
                local n, msg = FlingAllPlayers()
                SetParagraph(commandOutput, "Fling", msg)
                return
            elseif command:find("puxa tool", 1, true) or command:find("puxar tool", 1, true)
                or command:find("puxa todas", 1, true) or command:find("pull tool", 1, true) then
                local n, msg = PullAllTools()
                SetParagraph(commandOutput, "Pull Tools", msg)
                return
            elseif command:find("traz carro", 1, true) or command:find("puxa carro", 1, true)
                or command:find("bring car", 1, true) or command:find("veiculo", 1, true) then
                local ok, msg = BringNearestVehicle()
                SetParagraph(commandOutput, "Bring Vehicle", msg)
                return
            elseif command:find("cria ", 1, true) or command:find("criar ", 1, true)
                or command:find("tsunami", 1, true) or command:find("tornado", 1, true)
                or command:find("desastre", 1, true) then
                local name = command:match("cria%s+(.+)$") or command:match("criar%s+(.+)$") or command
                local n, msg = TryCreateOrTriggerDisaster(name)
                SetParagraph(commandOutput, "Try Disaster", msg)
                return
            elseif command:find("limpa desastre", 1, true) or command:find("clear disaster", 1, true) then
                local n, msg = ClearDisasterParts()
                SetParagraph(commandOutput, "Clear", msg)
                return
            end

            -- fallback scanner original
            local category, query, title
            if command:find("maç", 1, true) or command:find("maca", 1, true)
                or command:find("cura", 1, true) or command:find("vida", 1, true) then
                category, query, title = "GEAR", "apple", "Busca de itens de cura"
            elseif command:find("carro", 1, true) or command:find("veiculo", 1, true)
                or command:find("veículo", 1, true) then
                category, query, title = "VEHICLES", "", "Busca de veiculos"
            elseif command:find("tool", 1, true) or command:find("ferramenta", 1, true)
                or command:find("item", 1, true) then
                category, query, title = "GEAR", "", "Busca de ferramentas e itens"
            elseif command:find("tsunami", 1, true) or command:find("tornado", 1, true)
                or command:find("terremoto", 1, true) or command:find("raio", 1, true) then
                category, query, title = "DISASTERS", "", "Busca de desastres"
            elseif command:find("jogador", 1, true) then
                local name = command:match("jogador%s+(.+)$") or ""
                category, query, title = "PLAYERS", name, "Localizador de jogadores"
            else
                SetParagraph(commandOutput, "Comando nao reconhecido",
                    "OP: god | fly | fling | puxa tools | traz carro | cria tsunami | limpa desastre\n" ..
                    "Scanner: procure uma maca | me traz um carro | onde esta o tsunami")
                return
            end

            local found, examined = Scan(category, query)
            SetParagraph(commandOutput, title .. " (" .. #found .. ")", Summarize(found, examined))
        end,
    })

    local LogsTab = AddTab(MainWindow, {Title = "Logs", Border = true})
    AddSection(LogsTab, {Title = "Historico de operacoes"})
    local logsOutput = AddParagraph(LogsTab, {Title = "Logs", Desc = "Nenhuma operacao ainda."})
    AddButton(LogsTab, {
        Title = "Atualizar logs",
        Callback = function()
            SetParagraph(logsOutput, "Logs recentes", table.concat(logs, "\n"))
        end,
    })
    AddButton(LogsTab, {
        Title = "Limpar logs",
        Callback = function()
            table.clear(logs)
            SetParagraph(logsOutput, "Logs", "Historico limpo.")
        end,
    })

    local SettingsTab = AddTab(MainWindow, {Title = "Ajustes", Border = true})
    AddSection(SettingsTab, {Title = "Sistema"})
    AddParagraph(SettingsTab, {
        Title = "Compatibilidade e limites",
        Desc = "Leitura + acoes cliente em Workspace, ReplicatedStorage, Backpack, Character, PlayerGui e getnilinstances (se o executor tiver).\n" ..
            "GodMode/Fly/Noclip/Fling/Pull sao efeitos de cliente. Servidor pode rejeitar Parent/CFrame/FireServer.\n" ..
            "Criar desastre de verdade so funciona se existir remote que o servidor aceite.",
    })
    AddButton(SettingsTab, {
        Title = "Resetar Key",
        Desc = "Apaga a key salva e volta para a tela de autenticacao.",
        Callback = function()
            ClearSavedKey()
            if type(_G.JovizeiraExpire) == "function" then
                _G.JovizeiraExpire()
            end
        end,
    })
    AddButton(SettingsTab, {
        Title = "Fechar / descarregar",
        Desc = "Desconecta eventos e remove a interface do JOVIZEIRA.",
        Callback = function()
            if type(_G.JovizeiraCleanup) == "function" then
                _G.JovizeiraCleanup()
            end
        end,
    })

    Log("JOVIZEIRA AI v6.0 OVERPOWERED carregado no cliente.")
    Notify({Title = "JOVIZEIRA AI", Content = "v6 OVERPOWERED pronto: God, Fly, Fling, Pull Tools/Vehicles, Disaster try.", Duration = 5})
    RefreshOPStatus()
end

-- [6] Tela de Key reutilizada/adaptada da Source
local function ShowKeySystem()
    if KeyShowing then return end
    KeyShowing = true
    AddKeyBlur()

    KeyWindow = WindUI:CreateWindow({
        Title = "JOVIZEIRA AI",
        Author = "Sistema de Key",
        Size = FitSize(480, 410),
        Theme = "Dark",
        HasOutline = false,
        Transparent = true,
    })
    AddTag(KeyWindow, {Title = "JOVIZEIRA AI", Color = Color3.fromRGB(80, 165, 255), Radius = 6})

    local tab = AddTab(KeyWindow, {Title = "Acesso", Border = true})
    AddSection(tab, {Title = "Autenticacao"})
    AddParagraph(tab, {
        Title = "Bem-vindo",
        Desc = "Insira sua key para desbloquear o JOVIZEIRA AI.\nValidade local: 24 horas apos validacao.",
    })

    local enteredKey = ""
    local statusParagraph = AddParagraph(tab, {Title = "Status", Desc = "Aguardando key..."})

    AddInput(tab, {
        Title = "Sua Key",
        Desc = "Cole a key de acesso",
        Value = "",
        Placeholder = "Digite sua key",
        Callback = function(value) enteredKey = tostring(value or "") end,
    })

    AddButton(tab, {
        Title = "Verificar e entrar",
        Callback = function()
            local key = enteredKey:gsub("^%s+", ""):gsub("%s+$", "")
            if not CheckKey(key) then
                SetParagraph(statusParagraph, "Key invalida", "Confira a chave e tente novamente.")
                Notify({Title = "Key", Content = "Chave invalida.", Duration = 3})
                return
            end

            if writefile then
                pcall(writefile, SAVE_FILE, key)
            end
            SaveKeyTime()
            SetParagraph(statusParagraph, "Key aceita", "Abrindo JOVIZEIRA AI...")
            KeyShowing = false
            RemoveKeyBlur()
            task.spawn(function()
                task.wait(0.35)
                pcall(function() if KeyWindow then KeyWindow:Destroy() end end)
                KeyWindow = nil
                pcall(function() WindUI.Window = nil end)
                local built, buildError = pcall(BuildHub)
                if built then
                    StartKeyTimer()
                else
                    warn("[JOVIZEIRA AI] Falha ao montar a hub: " .. tostring(buildError))
                    Notify({
                        Title = "JOVIZEIRA AI - erro",
                        Content = "A key foi aceita, mas a hub falhou ao abrir. Veja o console do Delta.",
                        Duration = 8,
                    })
                end
            end)
        end,
    })

    AddButton(tab, {
        Title = "Limpar key salva",
        Callback = function()
            ClearSavedKey()
            SetParagraph(statusParagraph, "Key removida", "Digite novamente para entrar.")
        end,
    })
    AddParagraph(tab, {
        Title = "Validade e creditos",
        Desc = "Key valida por 24 horas neste dispositivo.\nBase original: NEXUS HUB - Angel e PH.\nAdaptacao OVERPOWERED: JOVIZEIRA AI.",
    })
end

-- [7] Expiracao e cleanup
_G.JovizeiraExpire = function()
    if Expiring then return end
    Expiring = true
    TimerStop = true
    DisconnectAll()
    pcall(function() if MainWindow then MainWindow:Destroy() end end)
    MainWindow = nil
    ClearSavedKey()
    RemoveKeyBlur()
    KeyShowing = false
    task.spawn(function()
        task.wait(0.25)
        Expiring = false
        ShowKeySystem()
    end)
end

_G.JovizeiraCleanup = function()
    _G.JovizeiraRunId = nil
    TimerStop = true
    DisconnectAll()
    if NexusBgThread then pcall(task.cancel, NexusBgThread); NexusBgThread = nil end
    pcall(function() if MainWindow then MainWindow:Destroy() end end)
    pcall(function() if KeyWindow then KeyWindow:Destroy() end end)
    MainWindow, KeyWindow = nil, nil
    RemoveKeyBlur()
end

if HasValidKey() then
    BuildHub()
    StartKeyTimer()
else
    ShowKeySystem()
end
