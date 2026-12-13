--=====================================================================
-- NEXUS HUB
-- Creditos: Angel e PH
-- Versao: v1
--=====================================================================

local loadstringFn = loadstring or load
if not table.clear then
	table.clear = function(t) for k in pairs(t) do t[k] = nil end end
end
local tickFn = tick or os.clock

local RUN_ID = tostring(tickFn()) .. tostring(math.random(1000, 9999))
if type(_G.NexusCleanup) == "function" then pcall(_G.NexusCleanup) end
_G.NexusRunId = RUN_ID
local function Alive() return _G.NexusRunId == RUN_ID end

local function httpGet(url)
	local ok, res = pcall(function() return game:HttpGet(url) end)
	if not ok then error("Falha HTTP: " .. url) end
	return res
end

local WINDUI_URL = "https://github.com/Footagesus/WindUI/releases/latest/download/main.lua"

local NEXUS_IMG = "rbxassetid://6031091004"

local WindUI
local function LoadWindUI()
	local src = httpGet(WINDUI_URL)
	local fn = loadstringFn(src)
	if not fn then error("loadstring nil para WindUI") end
	return fn()
end

WindUI = LoadWindUI()

local Players             = game:GetService("Players")
local RunService          = game:GetService("RunService")
local UserInputService    = game:GetService("UserInputService")
local GuiService          = game:GetService("GuiService")
local TweenService        = game:GetService("TweenService")
local ReplicatedStorage   = game:GetService("ReplicatedStorage")
local VirtualInputManager = game:GetService("VirtualInputManager")
local Workspace           = game:GetService("Workspace")
local Lighting            = game:GetService("Lighting")
local CoreGui             = game:GetService("CoreGui")
local HttpService         = game:GetService("HttpService")

local Player    = Players.LocalPlayer
local PlayerGui = Player:WaitForChild("PlayerGui")

pcall(function()
	local parents = { CoreGui, PlayerGui }
	pcall(function() local h = gethui and gethui() if h then table.insert(parents, h) end end)
	for _, p in ipairs(parents) do
		pcall(function()
			for _, g in ipairs(p:GetChildren()) do
				if g.Name == "NexusLoading" or g.Name == "NexusMini" or g.Name == "NexusOptimize" then g:Destroy() end
			end
		end)
	end
	for _, n in ipairs({ "NexusKeyBlur", "NexusLoadBlur" }) do
		local b = Lighting:FindFirstChild(n)
		if b then b:Destroy() end
	end
	local pf = Workspace:FindFirstChild("NexusHubPredict")
	if pf then pf:Destroy() end
	local pf2 = Workspace:FindFirstChild("NexusClientPredict")
	if pf2 then pf2:Destroy() end
	local pf3 = Workspace:FindFirstChild("NexusReachSphere")
	if pf3 then pf3:Destroy() end
end)

local IS_MOBILE = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled

local function GetViewport()
	local v = Vector2.new(1280, 720)
	pcall(function() v = Workspace.CurrentCamera.ViewportSize end)
	return v
end

local function FitSize(w, h)
	local vp = GetViewport()
	return UDim2.fromOffset(
		math.floor(math.clamp(w, 300, math.max(300, vp.X * 0.92))),
		math.floor(math.clamp(h, 220, math.max(220, vp.Y * 0.85)))
	)
end

local FPS = 60
local FpsConn
FpsConn = RunService.Heartbeat:Connect(function(dt)
	if not Alive() then FpsConn:Disconnect() return end
	if dt > 0 then FPS = FPS + ((1 / dt) - FPS) * 0.05 end
end)

local function GetPing()
	local ok, v = pcall(function()
		return math.floor(game:GetService("Stats").Network.ServerStatsItem["Data Ping"]:GetValue())
	end)
	return ok and v or 0
end

local function RemoveBlur()
	pcall(function()
		local b = Lighting:FindFirstChild("NexusKeyBlur")
		if b then b:Destroy() end
	end)
end

local function AddKeyBlur()
	RemoveBlur()
	pcall(function()
		local b = Instance.new("BlurEffect")
		b.Name = "NexusKeyBlur"
		b.Size = 0
		b.Parent = Lighting
		TweenService:Create(b, TweenInfo.new(0.6), { Size = 20 }):Play()
	end)
end

local function ApplyTheme(lib)
	pcall(function()
		lib:AddTheme({
			Name = "Nexus",
			Accent = lib:Gradient({
				["0"]   = { Color = Color3.fromHex("#ffffff"), Transparency = 0 },
				["50"]  = { Color = Color3.fromHex("#d9d9d9"), Transparency = 0 },
				["100"] = { Color = Color3.fromHex("#555555"), Transparency = 0 },
			}, { Rotation = 90 }),
			Dialog = Color3.fromHex("#0b0b0b"),
			Outline = Color3.fromHex("#d9d9d9"),
			Text = Color3.fromHex("#ffffff"),
			Placeholder = Color3.fromHex("#bfbfbf"),
			Button = lib:Gradient({
				["0"]   = { Color = Color3.fromHex("#2c2c2c"), Transparency = 0 },
				["100"] = { Color = Color3.fromHex("#161616"), Transparency = 0 },
			}, { Rotation = 90 }),
			Icon = Color3.fromHex("#ffffff"),
			Toggle = Color3.fromHex("#d9d9d9"),
			Slider = Color3.fromHex("#d9d9d9"),
			Checkbox = Color3.fromHex("#d9d9d9"),
			SliderIcon = Color3.fromHex("#ffffff"),
			Primary = Color3.fromHex("#d9d9d9"),
			Background = lib:Gradient({
				["0"]   = { Color = Color3.fromHex("#080808"), Transparency = 0.1 },
				["100"] = { Color = Color3.fromHex("#1b1b1b"), Transparency = 0.1 },
			}, { Rotation = 125 }),
			PanelBackground = Color3.fromHex("#101010"),
			PanelBackgroundTransparency = 0.18,
			LabelBackground = Color3.fromHex("#000000"),
			LabelBackgroundTransparency = 0.7,
			ElementBackground = Color3.fromHex("#1d1d1d"),
			ElementBackgroundTransparency = 0.2,
		})
		lib:SetTheme("Nexus")
	end)
end

ApplyTheme(WindUI)

local function ApplyKeyTheme(lib)
	pcall(function()
		lib:AddTheme({
			Name = "NexusKeys",
			Accent = lib:Gradient({
				["0"]   = { Color = Color3.fromHex("#ffffff"), Transparency = 0 },
				["50"]  = { Color = Color3.fromHex("#d9d9d9"), Transparency = 0 },
				["100"] = { Color = Color3.fromHex("#555555"), Transparency = 0 },
			}, { Rotation = 90 }),
			Dialog = Color3.fromHex("#070707"),
			Outline = Color3.fromHex("#d9d9d9"),
			Text = Color3.fromHex("#ffffff"),
			Placeholder = Color3.fromHex("#bfbfbf"),
			Button = lib:Gradient({
				["0"]   = { Color = Color3.fromHex("#2e2e2e"), Transparency = 0 },
				["100"] = { Color = Color3.fromHex("#151515"), Transparency = 0 },
			}, { Rotation = 90 }),
			Icon = Color3.fromHex("#ffffff"),
			Toggle = Color3.fromHex("#d9d9d9"),
			Slider = Color3.fromHex("#d9d9d9"),
			Checkbox = Color3.fromHex("#d9d9d9"),
			SliderIcon = Color3.fromHex("#ffffff"),
			Primary = Color3.fromHex("#d9d9d9"),
			Background = lib:Gradient({
				["0"]   = { Color = Color3.fromHex("#050505"), Transparency = 0.08 },
				["100"] = { Color = Color3.fromHex("#1c1c1c"), Transparency = 0.08 },
			}, { Rotation = 135 }),
			PanelBackground = Color3.fromHex("#0e0e0e"),
			PanelBackgroundTransparency = 0.18,
			LabelBackground = Color3.fromHex("#000000"),
			LabelBackgroundTransparency = 0.65,
			ElementBackground = Color3.fromHex("#1a1a1a"),
			ElementBackgroundTransparency = 0.18,
		})
		lib:SetTheme("NexusKeys")
	end)
end

local function CallFirst(obj, names, data)
	if not obj then return nil end
	if type(data) == "table" then
		data.Icon, data.IconShape, data.IconColor, data.IconThemed, data.Image = nil, nil, nil, nil, nil
	end
	for _, m in ipairs(names) do
		if type(obj[m]) == "function" then
			local ok, res = pcall(obj[m], obj, data)
			if ok then return res or true end
		end
	end
	return nil
end

local function AddTag(window, data)       return CallFirst(window, { "Tag", "CreateTag", "AddTag" }, data) end
local function AddTab(window, data)       return CallFirst(window, { "Tab", "AddTab", "CreateTab" }, data) end
local function AddSection(tab, data)      return CallFirst(tab, { "Section", "AddSection", "CreateSection" }, data) end
local function AddParagraph(tab, data)    return CallFirst(tab, { "Paragraph", "AddParagraph", "CreateParagraph" }, data) end
local function AddButton(tab, data)       return CallFirst(tab, { "Button", "AddButton", "CreateButton" }, data) end
local function AddToggle(tab, data)       return CallFirst(tab, { "Toggle", "AddToggle", "CreateToggle" }, data) end
local function AddSlider(tab, data)       return CallFirst(tab, { "Slider", "AddSlider", "CreateSlider" }, data) end
local function AddDropdown(tab, data)     return CallFirst(tab, { "Dropdown", "AddDropdown", "CreateDropdown" }, data) end
local function AddInput(tab, data)        return CallFirst(tab, { "Input", "AddInput", "CreateInput", "TextBox" }, data) end

local function SetParagraph(paragraph, title, desc)
	if not paragraph or paragraph == true then return end
	pcall(function() paragraph:SetTitle(title) end)
	pcall(function() paragraph:SetDesc(desc) end)
end

local function Notify(data)
	if not WindUI then return end
	if type(data) == "table" then data.Icon = nil end
	if type(WindUI.Notify) == "function" then
		pcall(function() WindUI:Notify(data) end)
	elseif WindUI.Notification and type(WindUI.Notification) == "function" then
		pcall(function() WindUI:Notification(data) end)
	end
end

local NxFX = { Osc = {}, Spin = {}, Pulse = {} }
local function RegisterOscGrad(g)  table.insert(NxFX.Osc, g)  end
local function RegisterSpinGrad(g) table.insert(NxFX.Spin, g) end
local function RegisterPulse(s)    table.insert(NxFX.Pulse, s) end

task.spawn(function()
	while Alive() do
		local t = tickFn()
		for i = #NxFX.Osc, 1, -1 do
			local g = NxFX.Osc[i]
			if g and g.Parent then pcall(function() g.Rotation = 90 + 18 * math.sin(t * 1.6) end)
			else table.remove(NxFX.Osc, i) end
		end
		for i = #NxFX.Spin, 1, -1 do
			local g = NxFX.Spin[i]
			if g and g.Parent then pcall(function() g.Rotation = (t * 25) % 360 end)
			else table.remove(NxFX.Spin, i) end
		end
		for i = #NxFX.Pulse, 1, -1 do
			local s = NxFX.Pulse[i]
			if s and s.Parent then pcall(function() s.Transparency = 0.45 + 0.2 * math.sin(t * 2.2) end)
			else table.remove(NxFX.Pulse, i) end
		end
		task.wait(0.25)
	end
end)

local NxStyler = { Attached = {} }

local function SafeFont(...)
	local ok, f = pcall(Font.new, ...)
	if ok then return f end
	return nil
end

local FONT_TITLE = SafeFont(Enum.Font.Bodoni, Enum.FontWeight.Bold, Enum.FontStyle.Normal)
	or SafeFont("rbxasset://fonts/families/Bodoni.json", Enum.FontWeight.Bold, Enum.FontStyle.Normal)
local FONT_BIG   = SafeFont("rbxasset://fonts/families/BuilderSans.json", Enum.FontWeight.SemiBold, Enum.FontStyle.Normal)
local FONT_BODY  = SafeFont("rbxasset://fonts/families/BuilderSans.json", Enum.FontWeight.Medium, Enum.FontStyle.Normal)
local FONT_TAG   = SafeFont("rbxasset://fonts/families/RomanAntique.json", Enum.FontWeight.Regular, Enum.FontStyle.Normal)

local function ApplyFont(obj, face, legacyEnum)
	if face then
		local ok = pcall(function() obj.FontFace = face end)
		if ok then return end
	end
	if legacyEnum then
		pcall(function() obj.Font = legacyEnum end)
	end
end

local NX_GOLD_HI  = Color3.fromHex("#ffffff")
local NX_GOLD_MID = Color3.fromHex("#d9d9d9")
local NX_GOLD_LO  = Color3.fromHex("#555555")

local function IsWindUiGui(gui)
	return gui:IsA("ScreenGui") and (gui.Name == "WindUI" or gui.Name:find("WindUI") ~= nil)
end

local function GetLargestWindowFrame(gui)
	local vp = Vector2.new(1920, 1080)
	pcall(function() vp = Workspace.CurrentCamera.ViewportSize end)
	local root, bestArea = nil, 0
	for _, obj in ipairs(gui:GetDescendants()) do
		if (obj:IsA("Frame") or obj:IsA("CanvasGroup")) and obj.Visible then
			local abs = obj.AbsoluteSize
			if abs.X >= 300 and abs.Y >= 250 and abs.X <= vp.X * .95 and abs.Y <= vp.Y * .95 then
				local area = abs.X * abs.Y
				if area > bestArea then bestArea = area root = obj end
			end
		end
	end
	return root
end

local function GetGuiParents()
	local parents = { CoreGui, PlayerGui }
	pcall(function()
		local h = gethui and gethui()
		if h then table.insert(parents, h) end
	end)
	return parents
end

local function StyleElement(obj)
	do return end
	pcall(function()
		if not (obj:IsA("TextLabel") or obj:IsA("TextButton") or obj:IsA("TextBox")) then return end

		local txt = tostring(obj.Text or "")
		local lowerName = string.lower(obj.Name or "")

		if txt:find("NEXUS HUB") then
			ApplyFont(obj, FONT_TITLE, Enum.Font.Bodoni)
			if obj.TextSize < 19 then obj.TextSize = 20 end
			obj.TextColor3 = NX_GOLD_HI

			if not obj:FindFirstChild("NxTitleGrad") then
				local grad = Instance.new("UIGradient")
				grad.Name = "NxTitleGrad"
				grad.Color = ColorSequence.new({
					ColorSequenceKeypoint.new(0,    NX_GOLD_HI),
					ColorSequenceKeypoint.new(0.55, NX_GOLD_MID),
					ColorSequenceKeypoint.new(1,    NX_GOLD_LO),
				})
				grad.Rotation = 90
				grad.Parent = obj
				RegisterOscGrad(grad)
			end

			if not obj:FindFirstChild("NxTitleStroke") then
				local stroke = Instance.new("UIStroke")
				stroke.Name = "NxTitleStroke"
				stroke.Color = Color3.fromHex("#3a3a3a")
				stroke.Transparency = 0.25
				stroke.Thickness = 1
				stroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual
				stroke.Parent = obj
			end
			return
		end

		if lowerName:find("tag") or (obj.Parent and string.lower(obj.Parent.Name or ""):find("tag")) then
			ApplyFont(obj, FONT_TAG, Enum.Font.Antique)
			return
		end

		if (obj.TextSize or 14) >= 17 then
			ApplyFont(obj, FONT_BIG, Enum.Font.GothamBold)
		else
			ApplyFont(obj, FONT_BODY, Enum.Font.Gotham)
		end
	end)
end


local NexusUserCards = {}

local NexusBgs = {}
local NexusBgThread = nil

local function RefreshNexusBgs()
	for i = #NexusBgs, 1, -1 do
		local holder = NexusBgs[i]
		if holder and holder.Parent then
			local img = holder:FindFirstChild("NexusImg")
			if img then
				img.ImageTransparency = 0.55
				img.ImageColor3 = Color3.fromRGB(255, 255, 255)
			end
		else
			table.remove(NexusBgs, i)
		end
	end
end

local function ApplyNexusBackground()
	if NexusBgThread then
		pcall(task.cancel, NexusBgThread)
		NexusBgThread = nil
	end

	NexusBgThread = task.spawn(function()
		local function GetParents()
			local parents = {}
			pcall(function() table.insert(parents, CoreGui) end)
			pcall(function() table.insert(parents, PlayerGui) end)
			pcall(function()
				local h = gethui and gethui()
				if h then table.insert(parents, h) end
			end)
			return parents
		end

		local function Decorate(gui)
			if not gui or not gui.Parent then return end

			local vp = Vector2.new(1920, 1080)
			pcall(function() vp = Workspace.CurrentCamera.ViewportSize end)

			local windowRoot, bestArea = nil, 0
			for _, obj in ipairs(gui:GetDescendants()) do
				if (obj:IsA("Frame") or obj:IsA("CanvasGroup")) and obj.Visible then
					local abs = obj.AbsoluteSize
					local pos = obj.AbsolutePosition
					if abs.X >= 400 and abs.Y >= 300
						and abs.X <= vp.X * 0.95 and abs.Y <= vp.Y * 0.95
						and pos.X >= 0 and pos.Y >= 0 then
						local area = abs.X * abs.Y
						if area > bestArea then
							bestArea = area
							windowRoot = obj
						end
					end
				end
			end
			if not windowRoot then return end

			local rootPos = windowRoot.AbsolutePosition
			local panel, panelArea = nil, 0
			for _, obj in ipairs(windowRoot:GetDescendants()) do
				if (obj:IsA("Frame") or obj:IsA("CanvasGroup") or obj:IsA("ScrollingFrame")) and obj.Visible then
					local pos = obj.AbsolutePosition
					local abs = obj.AbsoluteSize
					if pos.X >= rootPos.X + 100 and abs.X >= 200 and abs.Y >= 150
						and abs.X <= vp.X * 0.95 and abs.Y <= vp.Y * 0.95 then
						local area = abs.X * abs.Y
						if area > panelArea then
							panelArea = area
							panel = obj
						end
					end
				end
			end

			local container = panel or windowRoot
			pcall(function() container.ClipsDescendants = true end)

			for _, h in ipairs(container:GetChildren()) do
				if h.Name == "NexusWatermark" then return end
			end

			local holder = Instance.new("Frame")
			holder.Name = "NexusWatermark"
			holder.BackgroundTransparency = 1
			holder.Size = UDim2.fromScale(1, 1)
			holder.Position = UDim2.fromScale(0, 0)
			holder.ZIndex = 0
			holder.ClipsDescendants = true
			holder.Parent = container

			local corner = Instance.new("UICorner")
			corner.CornerRadius = UDim.new(0, 8)
			corner.Parent = holder

			local img = Instance.new("ImageLabel")
			img.Name = "NexusImg"
			img.Image = NEXUS_IMG
			img.ImageTransparency = 0.55
			img.ImageColor3 = Color3.fromRGB(255, 255, 255)
			img.BackgroundTransparency = 1
			img.Size = UDim2.fromScale(1, 1)
			img.Position = UDim2.fromScale(0, 0)
			img.ZIndex = 0
			img.ScaleType = Enum.ScaleType.Fit
			img.Parent = holder

			local grad = Instance.new("UIGradient")
			grad.Transparency = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0.05),
				NumberSequenceKeypoint.new(0.5, 0.35),
				NumberSequenceKeypoint.new(1, 0.65),
			})
			grad.Rotation = 90
			grad.Parent = img

			local grad2 = Instance.new("UIGradient")
			grad2.Transparency = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0.55),
				NumberSequenceKeypoint.new(0.25, 1),
				NumberSequenceKeypoint.new(1, 1),
			})
			grad2.Rotation = 0
			grad2.Parent = img

			table.insert(NexusBgs, holder)
			RefreshNexusBgs()
		end

		while Alive() do
			for _, parent in ipairs(GetParents()) do
				pcall(function()
					for _, gui in ipairs(parent:GetChildren()) do
						if IsWindUiGui(gui) then
							Decorate(gui)
						end
					end
				end)
			end
			task.wait(1)
		end
	end)
end

local Character, Humanoid, Root
local function UpdateCharacter(char)
	Character = char
	Humanoid = char:WaitForChild("Humanoid", 5)
	Root = char:WaitForChild("HumanoidRootPart", 5)
end
UpdateCharacter(Player.Character or Player.CharacterAdded:Wait())
Player.CharacterAdded:Connect(function(char)
	task.wait(.2)
	UpdateCharacter(char)
end)

local function ClearWindUI()
	for _, parent in ipairs(GetGuiParents()) do
		pcall(function()
			for _, gui in ipairs(parent:GetChildren()) do
				if IsWindUiGui(gui) then
					pcall(function()
						local old = gui:FindFirstChild("NexusWatermark", true)
						if old then old:Destroy() end
						local card = gui:FindFirstChild("NexusUserCard", true)
						if card then card:Destroy() end
					end)
					gui:Destroy()
				end
			end
		end)
	end
	table.clear(NexusBgs)
	table.clear(NexusUserCards)
end

local function FreshWindUI(themeName)
	ClearWindUI()
	task.wait(0.3)
	WindUI = LoadWindUI()
	ApplyTheme(WindUI)
	if themeName == "NexusKeys" then
		ApplyKeyTheme(WindUI)
		pcall(function() WindUI:SetTheme("NexusKeys") end)
	end
end

local LoadingGui, LoadingDone, LoadingConn = nil, false, nil
local LoadingState = { Target = 0, Shown = 0, Step = 0 }

local LOADING_STEPS = {
	{ at = 0,   msg = "Preparando o hub..." },
	{ at = 20,  msg = "Carregando modulos..." },
	{ at = 45,  msg = "Afiando as espadas..." },
	{ at = 70,  msg = "Posicionando as tropas..." },
	{ at = 90,  msg = "Coroando o General..." },
	{ at = 100, msg = "Hub pronto!" },
}

local LOADING_TIPS = {
	"Dica: aperte K para abrir e fechar o hub.",
	"Dica: ajuste a distancia de defesa na aba Defesa.",
	"Dica: use Trajetoria para ver a previsao da bola.",
	"Dica: entre no Discord para novidades e keys.",
}

local function Tw(obj, t, props, style, dir)
	local tw = TweenService:Create(
		obj,
		TweenInfo.new(t, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out),
		props
	)
	tw:Play()
	return tw
end

local function SetLoadingTarget(p)
	LoadingState.Target = math.max(LoadingState.Target, math.min(p, 100))
end

local function ShowLoading()
	pcall(function()
		if LoadingConn then LoadingConn:Disconnect() LoadingConn = nil end
		if LoadingGui then LoadingGui:Destroy() end
	end)
	LoadingDone = false
	LoadingState.Target, LoadingState.Shown, LoadingState.Step = 0, 0, 0
	LoadingState.Mul, LoadingState.MulTarget = 0.92, 1
	for _, p in ipairs(GetGuiParents()) do
		pcall(function()
			for _, g in ipairs(p:GetChildren()) do
				if g.Name == "NexusLoading" then g:Destroy() end
			end
		end)
	end

	local parent = PlayerGui
	pcall(function()
		local h = gethui and gethui()
		if h then parent = h end
	end)

	local GOLD_HI  = Color3.fromHex("#ffffff")
	local GOLD_MID = Color3.fromHex("#d9d9d9")
	local GOLD_LO  = Color3.fromHex("#555555")

	pcall(function()
		local old = Lighting:FindFirstChild("NexusLoadBlur")
		if old then old:Destroy() end
		local b = Instance.new("BlurEffect")
		b.Name = "NexusLoadBlur"
		b.Size = 0
		b.Parent = Lighting
		Tw(b, 0.6, { Size = 16 })
	end)

	local gui = Instance.new("ScreenGui")
	gui.Name = "NexusLoading"
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 999
	pcall(function() gui.ScreenInsets = Enum.ScreenInsets.None end)
	gui.ResetOnSpawn = false
	gui.Parent = parent
	LoadingGui = gui

	local root = Instance.new("CanvasGroup")
	root.Name = "Root"
	root.Size = UDim2.fromScale(1, 1)
	root.BackgroundColor3 = Color3.fromHex("#070707")
	root.BorderSizePixel = 0
	root.GroupTransparency = 1
	root.Parent = gui

	local rootGrad = Instance.new("UIGradient")
	rootGrad.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.fromHex("#050505")),
		ColorSequenceKeypoint.new(0.5, Color3.fromHex("#151515")),
		ColorSequenceKeypoint.new(1, Color3.fromHex("#050505")),
	})
	rootGrad.Rotation = 125
	rootGrad.Parent = root

	for _, top in ipairs({ true, false }) do
		local v = Instance.new("Frame")
		v.Size = UDim2.new(1, 0, 0.3, 0)
		v.Position = top and UDim2.fromScale(0, 0) or UDim2.fromScale(0, 0.7)
		v.BackgroundColor3 = Color3.new(0, 0, 0)
		v.BorderSizePixel = 0
		v.ZIndex = 2
		v.Parent = root
		local g = Instance.new("UIGradient")
		g.Rotation = top and 90 or 270
		g.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.1),
			NumberSequenceKeypoint.new(1, 1),
		})
		g.Parent = v
	end

	local particles = {}
	for i = 1, 28 do
		local p = Instance.new("Frame")
		local size = math.random(2, 5)
		p.Size = UDim2.fromOffset(size, size)
		p.BackgroundColor3 = (i % 2 == 0) and GOLD_HI or GOLD_MID
		p.BorderSizePixel = 0
		p.ZIndex = 1
		p.Parent = root
		local c = Instance.new("UICorner")
		c.CornerRadius = UDim.new(1, 0)
		c.Parent = p
		particles[i] = {
			f = p,
			x = math.random(),
			y = math.random(),
			speed = 0.02 + math.random() * 0.05,
			phase = math.random() * 6.28,
			base = 0.35 + math.random() * 0.4,
		}
	end

	local center = Instance.new("Frame")
	center.Name = "Center"
	center.Size = UDim2.fromOffset(440, 340)
	center.Position = UDim2.fromScale(0.5, 0.5)
	center.AnchorPoint = Vector2.new(0.5, 0.5)
	center.BackgroundTransparency = 1
	center.ZIndex = 5
	center.Parent = root

	local scale = Instance.new("UIScale")
	scale.Scale = 1
	scale.Parent = center

	local function MakeRing(size, thickness, trans)
		local ring = Instance.new("Frame")
		ring.Size = UDim2.fromOffset(size, size)
		ring.Position = UDim2.new(0.5, 0, 0, 70)
		ring.AnchorPoint = Vector2.new(0.5, 0.5)
		ring.BackgroundTransparency = 1
		ring.ZIndex = 5
		ring.Parent = center
		local rc = Instance.new("UICorner")
		rc.CornerRadius = UDim.new(1, 0)
		rc.Parent = ring
		local rs = Instance.new("UIStroke")
		rs.Color = GOLD_HI
		rs.Thickness = thickness
		rs.Transparency = trans
		rs.Parent = ring
		local rg = Instance.new("UIGradient")
		rg.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0),
			NumberSequenceKeypoint.new(0.6, 0),
			NumberSequenceKeypoint.new(0.601, 1),
			NumberSequenceKeypoint.new(1, 1),
		})
		rg.Parent = rs
		return ring, rg, rs
	end
	local ring1, ring1g = MakeRing(124, 2.5, 0)
	local ring2, ring2g = MakeRing(100, 1.5, 0.25)

	local emblem = Instance.new("TextLabel")
	emblem.Size = UDim2.fromOffset(80, 80)
	emblem.Position = UDim2.new(0.5, 0, 0, 70)
	emblem.AnchorPoint = Vector2.new(0.5, 0.5)
	emblem.BackgroundTransparency = 1
	emblem.Text = "N"
	emblem.Font = Enum.Font.Bodoni
	emblem.TextSize = 54
	emblem.TextColor3 = GOLD_HI
	emblem.TextTransparency = 1
	emblem.ZIndex = 6
	emblem.Parent = center
	local emblemGrad = Instance.new("UIGradient")
	emblemGrad.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, GOLD_HI),
		ColorSequenceKeypoint.new(1, GOLD_LO),
	})
	emblemGrad.Rotation = 90
	emblemGrad.Parent = emblem

	local titleHolder = Instance.new("Frame")
	titleHolder.Size = UDim2.new(1, 0, 0, 40)
	titleHolder.Position = UDim2.new(0, 0, 0, 150)
	titleHolder.BackgroundTransparency = 1
	titleHolder.ZIndex = 5
	titleHolder.Parent = center
	local tl = Instance.new("UIListLayout")
	tl.FillDirection = Enum.FillDirection.Horizontal
	tl.HorizontalAlignment = Enum.HorizontalAlignment.Center
	tl.VerticalAlignment = Enum.VerticalAlignment.Center
	tl.Padding = UDim.new(0, 2)
	tl.SortOrder = Enum.SortOrder.LayoutOrder
	tl.Parent = titleHolder

	local word = "NEXUS HUB"
	for i = 1, #word do
		local ch = word:sub(i, i)
		local l = Instance.new("TextLabel")
		l.LayoutOrder = i
		l.BackgroundTransparency = 1
		if ch == " " then
			l.Size = UDim2.fromOffset(14, 40)
			l.Text = ""
		else
			l.AutomaticSize = Enum.AutomaticSize.X
			l.Size = UDim2.fromOffset(0, 40)
			l.Text = ch
		end
		l.Font = Enum.Font.Bodoni
		l.TextSize = 30
		l.TextColor3 = GOLD_HI
		l.TextTransparency = 1
		l.ZIndex = 6
		l.Parent = titleHolder
		local lg = Instance.new("UIGradient")
		lg.Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, GOLD_HI),
			ColorSequenceKeypoint.new(0.6, GOLD_MID),
			ColorSequenceKeypoint.new(1, GOLD_LO),
		})
		lg.Rotation = 90
		lg.Parent = l
		task.delay(0.3 + i * 0.05, function()
			if l and l.Parent then Tw(l, 0.45, { TextTransparency = 0 }) end
		end)
	end

	local sub = Instance.new("TextLabel")
	sub.Size = UDim2.new(1, 0, 0, 16)
	sub.Position = UDim2.new(0, 0, 0, 190)
	sub.BackgroundTransparency = 1
	sub.Text = "NEXUS HUB"
	sub.Font = Enum.Font.Gotham
	sub.TextSize = 11
	sub.TextColor3 = Color3.fromHex("#bfbfbf")
	sub.TextTransparency = 1
	sub.ZIndex = 6
	sub.Parent = center

	local status = Instance.new("TextLabel")
	status.Name = "Status"
	status.Size = UDim2.new(1, 0, 0, 18)
	status.Position = UDim2.new(0, 0, 0, 228)
	status.BackgroundTransparency = 1
	status.Text = LOADING_STEPS[1].msg
	status.Font = Enum.Font.GothamMedium
	status.TextSize = 13
	status.TextColor3 = Color3.fromHex("#d9d9d9")
	status.ZIndex = 6
	status.Parent = center

	local barBg = Instance.new("Frame")
	barBg.Size = UDim2.new(1, -80, 0, 6)
	barBg.Position = UDim2.new(0, 40, 0, 258)
	barBg.BackgroundColor3 = Color3.fromHex("#1a1a1a")
	barBg.BorderSizePixel = 0
	barBg.ZIndex = 6
	barBg.Parent = center
	local bbc = Instance.new("UICorner")
	bbc.CornerRadius = UDim.new(1, 0)
	bbc.Parent = barBg
	local bbs = Instance.new("UIStroke")
	bbs.Color = GOLD_MID
	bbs.Transparency = 0.7
	bbs.Parent = barBg

	local fill = Instance.new("Frame")
	fill.Size = UDim2.new(0, 0, 1, 0)
	fill.BackgroundColor3 = GOLD_MID
	fill.BorderSizePixel = 0
	fill.ZIndex = 7
	fill.Parent = barBg
	local fc = Instance.new("UICorner")
	fc.CornerRadius = UDim.new(1, 0)
	fc.Parent = fill
	local fillGrad = Instance.new("UIGradient")
	fillGrad.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, GOLD_LO),
		ColorSequenceKeypoint.new(0.5, GOLD_HI),
		ColorSequenceKeypoint.new(1, GOLD_MID),
	})
	fillGrad.Parent = fill

	local pct = Instance.new("TextLabel")
	pct.Size = UDim2.new(1, 0, 0, 16)
	pct.Position = UDim2.new(0, 0, 0, 274)
	pct.BackgroundTransparency = 1
	pct.Text = "0%"
	pct.Font = Enum.Font.GothamBold
	pct.TextSize = 12
	pct.TextColor3 = GOLD_MID
	pct.ZIndex = 6
	pct.Parent = center

	local tip = Instance.new("TextLabel")
	tip.Size = UDim2.new(1, 0, 0, 16)
	tip.Position = UDim2.new(0, 0, 0, 308)
	tip.BackgroundTransparency = 1
	tip.Text = LOADING_TIPS[1]
	tip.Font = Enum.Font.Gotham
	tip.TextSize = 11
	tip.TextColor3 = Color3.fromHex("#bfbfbf")
	tip.ZIndex = 6
	tip.Parent = center

	Tw(root, 0.5, { GroupTransparency = 0 })
	Tw(emblem, 0.6, { TextTransparency = 0 })
	Tw(sub, 0.8, { TextTransparency = 0 })

	task.spawn(function()
		local i = 1
		while gui.Parent and not LoadingDone do
			task.wait(2.2)
			if LoadingDone or not tip.Parent then break end
			i = i % #LOADING_TIPS + 1
			Tw(tip, 0.2, { TextTransparency = 1 })
			task.wait(0.22)
			tip.Text = LOADING_TIPS[i]
			Tw(tip, 0.2, { TextTransparency = 0 })
		end
	end)

	local function SetStatus(msg)
		task.spawn(function()
			if not status.Parent then return end
			Tw(status, 0.12, { TextTransparency = 1 })
			task.wait(0.13)
			status.Text = msg
			Tw(status, 0.15, { TextTransparency = 0 })
		end)
	end

	LoadingConn = RunService.RenderStepped:Connect(function(dt)
		local t = tickFn()

		local vp = GetViewport()
		local base = math.clamp(math.min(vp.X / 520, vp.Y / 400), 0.55, 1.25)
		LoadingState.Mul = LoadingState.Mul + (LoadingState.MulTarget - LoadingState.Mul) * math.min(1, dt * 7)
		scale.Scale = base * LoadingState.Mul

		if not LoadingDone and LoadingState.Target < 92 then
			LoadingState.Target = math.min(92, LoadingState.Target + dt * 9 * (1 - LoadingState.Target / 100))
		end
		LoadingState.Shown = LoadingState.Shown + (LoadingState.Target - LoadingState.Shown) * math.min(1, dt * 5)

		local shown = LoadingState.Shown
		fill.Size = UDim2.new(shown / 100, 0, 1, 0)
		pct.Text = math.floor(shown + 0.5) .. "%"
		fillGrad.Offset = Vector2.new(((t * 0.8) % 2) - 1, 0)

		local idx = 1
		for i, s in ipairs(LOADING_STEPS) do
			if shown >= s.at - 0.5 then idx = i end
		end
		if idx ~= LoadingState.Step then
			LoadingState.Step = idx
			SetStatus(LOADING_STEPS[idx].msg)
		end

		ring1g.Rotation = (t * 140) % 360
		ring2g.Rotation = 360 - ((t * 90) % 360)
		emblem.TextSize = 54 + math.sin(t * 2.4) * 2

		for _, p in ipairs(particles) do
			p.y = p.y - p.speed * dt
			if p.y < -0.05 then
				p.y = 1.05
				p.x = math.random()
			end
			p.f.Position = UDim2.fromScale(p.x + math.sin(t * 0.8 + p.phase) * 0.012, p.y)
			p.f.BackgroundTransparency = 1 - p.base * (0.6 + 0.4 * math.sin(t * 2 + p.phase))
		end
	end)
end

local function HideLoading()
	LoadingDone = true
	LoadingState.Target = 100
	local gui = LoadingGui
	if not gui or not gui.Parent then return end

	local t0 = tickFn()
	while LoadingState.Shown < 99.4 and tickFn() - t0 < 1.5 do task.wait() end
	task.wait(0.35)

	local root = gui:FindFirstChild("Root")
	local center = root and root:FindFirstChild("Center")
	local scale = center and center:FindFirstChildOfClass("UIScale")

	if root then Tw(root, 0.6, { GroupTransparency = 1 }) end
	LoadingState.MulTarget = 1.1
	pcall(function()
		local b = Lighting:FindFirstChild("NexusLoadBlur")
		if b then
			Tw(b, 0.6, { Size = 0 })
			task.delay(0.7, function() if b then b:Destroy() end end)
		end
	end)

	task.wait(0.65)
	if LoadingConn then LoadingConn:Disconnect() LoadingConn = nil end
	pcall(function() gui:Destroy() end)
	LoadingGui = nil
end

local function PolishWindow(win)
	if not win then return end
	pcall(function()
		win:EditOpenButton({
			Title = "NEXUS HUB",
			CornerRadius = UDim.new(0, 16),
			StrokeThickness = 2,
			Color = ColorSequence.new(
				Color3.fromHex("#ffffff"),
				Color3.fromHex("#555555")
			),
			OnlyMobile = false,
			Enabled = false,
			Draggable = true,
		})
	end)
end

local VALID_KEYS   = { ["nexus ybm"] = true }
local SAVE_FILE    = "nexus_hub_key.txt"
local SAVE_TIME    = "nexus_hub_key_time.txt"
local KEY_DURATION = 24 * 60 * 60

local function Now()
	return os.time and os.time() or math.floor(tickFn())
end

local function CheckKey(key) return type(key) == "string" and VALID_KEYS[string.lower(key)] == true end

local function SaveKeyTime()
	if writefile then pcall(writefile, SAVE_TIME, tostring(Now())) end
end

local function GetKeyTime()
	if not isfile or not readfile then return nil end
	local ok, timeStr = pcall(readfile, SAVE_TIME)
	if ok and timeStr then return tonumber(timeStr) end
	return nil
end

local function IsKeyExpired()
	local savedTime = GetKeyTime()
	if not savedTime then return true end
	return (Now() - savedTime) >= KEY_DURATION
end

local function GetRemainingTime()
	local savedTime = GetKeyTime()
	if not savedTime then return 0 end
	return math.max(0, KEY_DURATION - (Now() - savedTime))
end

local function FormatTime(seconds)
	seconds = math.floor(seconds)
	local h = math.floor(seconds / 3600)
	local m = math.floor((seconds % 3600) / 60)
	local s = seconds % 60
	return string.format("%02d:%02d:%02d", h, m, s)
end

local function HasValidKey()
	if not isfile or not readfile then return false end
	local ok, key = pcall(readfile, SAVE_FILE)
	if not ok or not key or not CheckKey(key) then return false end
	if IsKeyExpired() then return false end
	return true
end

local function ClearSavedKey()
	pcall(function()
		if delfile then
			if isfile and isfile(SAVE_FILE) then delfile(SAVE_FILE) end
			if isfile and isfile(SAVE_TIME) then delfile(SAVE_TIME) end
		end
	end)
end

local Cfg = {
	AutoDive = false, AutoCatch = false, AutoPosition = false, Mode = "Legit",
	DiveRange = 30, CatchRange = 6,
	MinSpeed = 0, MaxSpeed = 200,
	Predict = false, PredictTime = .40,
	DiveCD = 0.2, CatchCooldown = 0.2,
	DiveHigh = 2.5, DiveSide = 0.35,
	Theme = "Nexus",
	DiveLook = 0.2,
	MiniShow = true,
	ReachOn = false, ReachDist = 5, ReachSphere = true,
	LagOn = false, LagLevel = "Medio",
	ReachActive = false,
	OrbVisual = 10,
	HitboxSize = 1,
}

local CFG_FILE = "nexus_cfg.json"
local SAVEABLE = { "Mode", "DiveRange", "CatchRange", "MinSpeed", "MaxSpeed", "Predict", "PredictTime",
	"DiveCD", "CatchCooldown", "DiveHigh", "DiveSide", "Theme", "DiveLook", "MiniShow", "ReachDist", "ReachSphere", "LagLevel",
	}
pcall(function()
	if isfile and readfile and isfile(CFG_FILE) then
		local data = HttpService:JSONDecode(readfile(CFG_FILE))
		for _, k in ipairs(SAVEABLE) do
			if data[k] ~= nil and type(data[k]) == type(Cfg[k]) then Cfg[k] = data[k] end
		end
	end
end)

Cfg.AutoDive, Cfg.AutoCatch, Cfg.Predict = false, false, false

local SaveQueued = false
local function SaveCfg()
	if SaveQueued or not writefile then return end
	SaveQueued = true
	task.delay(1, function()
		SaveQueued = false
		pcall(function()
			local out = {}
			for _, k in ipairs(SAVEABLE) do out[k] = Cfg[k] end
			writefile(CFG_FILE, HttpService:JSONEncode(out))
		end)
	end)
end
local function SetCfg(k, v) Cfg[k] = v SaveCfg() end

local LastDive, LastCatch, KickBlockedUntil, CatchBlockedUntil = 0, 0, 0, 0
local DIVE = {
	MinDist = 1, MinSpeed = 15,
	BallTouchDist = 8, PostTouchBlock = 1.5,
	KickCooldown = 2.0,
	MinAlign = 0.3, JumpGap = 0.8, BtnDebounce = 0.2,
	LastJump = 0, LastButton = nil, LastButtonTime = 0, LastNearBall = 0,
	Conns = {},
}
local BallControlled = false
local HasCaughtThisTurn = false
local Connection
local BallDetectionConnection = nil
local GKNames = {"High Dive Left","High Dive Right","Dive Left","Dive Right","High Catch","Low Catch","Front Dive","Reflex"}
local Buttons = {}

local OriginalFieldColors = {}
local FieldColors = {
	["Preto"]        = Color3.fromRGB(20, 20, 20),
	["Azul"]         = Color3.fromRGB(0, 102, 255),
	["Ciano"]        = Color3.fromRGB(0, 255, 255),
	["Verde"]        = Color3.fromRGB(34, 177, 76),
	["Verde Escuro"] = Color3.fromRGB(0, 80, 0),
}

local function IsFieldPart(obj)
	if not obj or not obj:IsA("BasePart") then return false end
	local name = obj.Name:lower()
	if name:find("line") or name:find("linha") or name:find("net") or name:find("rede")
		or name:find("goal") or name:find("trave") or name:find("wall") or name:find("parede") then
		return false
	end
	if obj.Color.R > 0.8 and obj.Color.G > 0.8 and obj.Color.B > 0.8 then return false end
	if name:find("grass") or name:find("pitch") or name:find("field") or name:find("grama")
		or name:find("gramado") or name:find("campo") then
		return true
	end
	if obj.Material == Enum.Material.Grass then return true end
	return false
end

local function SetFieldColor(color3)
	for _, obj in ipairs(Workspace:GetDescendants()) do
		if IsFieldPart(obj) then
			if not OriginalFieldColors[obj] then
				OriginalFieldColors[obj] = obj.Color
			end
			obj.Color = color3
		end
	end
end

local function RestoreFieldColor()
	for obj, color in pairs(OriginalFieldColors) do
		if obj and obj.Parent then obj.Color = color end
	end
	table.clear(OriginalFieldColors)
end

local PredictFolder = Instance.new("Folder")
PredictFolder.Name = "NexusClientPredict"
PredictFolder.Parent = Workspace
local PredictParts = {}
local LandingPart
local PRED = { Used = 0, LandUsed = false, Last = 0, Color = Color3.fromHex("#d9d9d9") } -- bege apagado (igual a interface)

local function ClearPredict()
	for i = 1, #PredictParts do
		local p = PredictParts[i]
		if p.Parent then p.Parent = nil end
	end
	PRED.Used = 0
	if LandingPart and LandingPart.Parent then LandingPart.Parent = nil end
	PRED.LandUsed = false
end

function PRED.Begin()
	PRED.Used = 0
	PRED.LandUsed = false
end

function PRED.End()
	for i = PRED.Used + 1, #PredictParts do
		local p = PredictParts[i]
		if p.Parent then p.Parent = nil end
	end
	if not PRED.LandUsed and LandingPart and LandingPart.Parent then LandingPart.Parent = nil end
end

local function CreateLine(a, b)
	local distance = (b - a).Magnitude
	if distance <= .01 then return end
	PRED.Used = PRED.Used + 1
	local p = PredictParts[PRED.Used]
	if not p then
		p = Instance.new("Part")
		p.Name = "PredictLine"
		p.Anchored = true
		p.CanCollide = false
		p.CanTouch = false
		p.CanQuery = false
		p.CastShadow = false
		p.Material = Enum.Material.Neon
		p.Color = PRED.Color
		PredictParts[PRED.Used] = p
	end
	p.Size = Vector3.new(.08, .08, distance)
	p.CFrame = CFrame.lookAt((a + b) / 2, b)
	if p.Parent ~= PredictFolder then p.Parent = PredictFolder end
end

local function CreateLanding(pos)
	if not LandingPart then
		LandingPart = Instance.new("Part")
		LandingPart.Name = "LandingPoint"
		LandingPart.Shape = Enum.PartType.Ball
		LandingPart.Size = Vector3.new(.5, .5, .5)
		LandingPart.Anchored = true
		LandingPart.CanCollide = false
		LandingPart.CanTouch = false
		LandingPart.CanQuery = false
		LandingPart.CastShadow = false
		LandingPart.Material = Enum.Material.Neon
		LandingPart.Color = PRED.Color
	end
	LandingPart.Position = pos + Vector3.new(0, .15, 0)
	if LandingPart.Parent ~= PredictFolder then LandingPart.Parent = PredictFolder end
	PRED.LandUsed = true
end

local BALL_NAMES = {
	ball = true, bola = true, tps = true, football = true,
	esa = true, mrs = true, prs = true, mps = true, sss = true,
	aifa = true, rbz = true, rsf = true, vef = true, saml = true,
}

local function IsBall(obj)
	if not obj or not obj:IsA("BasePart") then return false end
	if obj.Anchored then return false end
	if Character and obj:IsDescendantOf(Character) then return false end
	local model = obj:FindFirstAncestorOfClass("Model")
	if model and model:FindFirstChildOfClass("Humanoid") then return false end
	local name = obj.Name:lower()
	if not BALL_NAMES[name] then return false end
	return obj.Size.X >= .4 and obj.Size.X <= 8
end

local BallCache = { Set = {}, LastFull = 0 }

function BallCache.Loose(obj)
	if obj:IsA("BasePart") and BALL_NAMES[obj.Name:lower()] then BallCache.Set[obj] = true end
end

function BallCache.Scan()
	for _, obj in ipairs(Workspace:GetDescendants()) do
		BallCache.Loose(obj)
	end
end

function BallCache.Pick()
	local rootPos = Root.Position
	local closest, distance = nil, math.huge
	for obj in pairs(BallCache.Set) do
		if not obj.Parent then
			BallCache.Set[obj] = nil
		elseif IsBall(obj) then
			local d = (obj.Position - rootPos).Magnitude
			if d < distance then
				distance = d
				closest = obj
			end
		end
	end
	return closest
end

local function GetBall()
	if not Root then return nil end
	local ball = BallCache.Pick()
	if ball then return ball end
	local now = tickFn()
	if now - BallCache.LastFull >= 5 then
		BallCache.LastFull = now
		BallCache.Scan()
		return BallCache.Pick()
	end
	return nil
end

BallCache.Scan()
BallCache.Conn = Workspace.DescendantAdded:Connect(BallCache.Loose)

local function HighlightBall(ball)
	if not ball then return end
	local highlight = ball:FindFirstChild("NexusBallHighlight")
	if not highlight then
		highlight = Instance.new("Highlight")
		highlight.Name = "NexusBallHighlight"
		highlight.Adornee = ball
		highlight.FillColor = Color3.fromRGB(255, 0, 0)
		highlight.OutlineColor = Color3.fromRGB(255, 0, 0)
		highlight.FillTransparency = 0.4
		highlight.OutlineTransparency = 0
		highlight.Parent = ball
	end
	task.delay(10, function()
		if highlight and highlight.Parent then
			highlight:Destroy()
		end
	end)
end

local function UpdatePredict()
	if not Cfg.Predict then
		ClearPredict()
		return
	end
	local nowP = tickFn()
	if nowP - PRED.Last < 0.05 then return end
	PRED.Last = nowP
	local ball = GetBall()
	if not ball then
		ClearPredict()
		return
	end
	local velocity = ball.AssemblyLinearVelocity
	if velocity.Magnitude < Cfg.MinSpeed then
		ClearPredict()
		return
	end
	PRED.Begin()
	local previous = ball.Position
	local gravity = Vector3.new(0, -Workspace.Gravity * 0.95, 0)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = {Character, ball, PredictFolder}
	local step = 0.025
	local maxSteps = math.floor(Cfg.PredictTime / step)
	for i = 1, maxSteps do
		local t = i * step
		local nextPos = ball.Position + (velocity * t) + (0.5 * gravity * (t * t))
		local result = Workspace:Raycast(previous, nextPos - previous, params)
		if result then
			CreateLine(previous, result.Position)
			CreateLanding(result.Position)
			break
		end
		CreateLine(previous, nextPos)
		previous = nextPos
	end
	PRED.End()
end

local function ScanButtons()
	table.clear(Buttons)
	if not PlayerGui then return end
	for _, obj in ipairs(PlayerGui:GetDescendants()) do
		if obj:IsA("TextButton") or obj:IsA("ImageButton") then
			local text = ""
			pcall(function() text = obj.Text end)
			for _, name in ipairs(GKNames) do
				if text:lower() == name:lower() or obj.Name:lower() == name:lower() then
					Buttons[name] = obj
					break
				end
			end
		end
	end
end

local function FindButton(name)
	local button = Buttons[name]
	if button and button.Parent then return button end
	ScanButtons()
	return Buttons[name]
end

local function Press(name)
	local button = FindButton(name)
	if not button then return false end
	local success = false
	if typeof(firesignal) == "function" then
		success = pcall(function()
			firesignal(button.Activated)
			firesignal(button.MouseButton1Click)
			pcall(function()
				firesignal(button.MouseButton1Down)
				firesignal(button.MouseButton1Up)
			end)
		end)
	end
	if not success then
		local pos = button.AbsolutePosition + (button.AbsoluteSize / 2)
		local inset = GuiService:GetGuiInset()
		VirtualInputManager:SendMouseButtonEvent(pos.X, pos.Y + inset.Y, 0, true, game, 0)
		VirtualInputManager:SendMouseButtonEvent(pos.X, pos.Y + inset.Y, 0, false, game, 0)
	end
	return true
end

local CatchRemote
pcall(function()
	CatchRemote = ReplicatedStorage:FindFirstChild("CatchBall", true)
end)

local function FireCatch(ball)
	if not CatchRemote then return end
	pcall(function()
		if CatchRemote:IsA("RemoteEvent") then
			CatchRemote:FireServer(ball)
		elseif CatchRemote:IsA("RemoteFunction") then
			CatchRemote:InvokeServer(ball)
		end
	end)
end

local function CheckBallControl()
	local ball = GetBall()
	if not ball or not Root then
		BallControlled = false
		return
	end
	local distance = (ball.Position - Root.Position).Magnitude
	local speed = ball.AssemblyLinearVelocity.Magnitude
	BallControlled = distance < 3.0 and speed < 4
	if distance > 6.0 then
		HasCaughtThisTurn = false
	end
end

local function BlockCatch(time)
	CatchBlockedUntil = math.max(CatchBlockedUntil, tickFn() + (time or .5))
end

local function CatchBlocked()
	return tickFn() < CatchBlockedUntil
end

local function DiveOnGround()
	if not Humanoid then return false end
	local ok, state = pcall(function() return Humanoid:GetState() end)
	if not ok then return true end
	return state == Enum.HumanoidStateType.Running
		or state == Enum.HumanoidStateType.RunningNoPhysics
		or state == Enum.HumanoidStateType.Landed
end

local function DiveJump()
	if not Humanoid or not DiveOnGround() then return end
	if tickFn() - DIVE.LastJump < DIVE.JumpGap then return end
	DIVE.LastJump = tickFn()
	pcall(function() Humanoid.Jump = true end)
	pcall(function() Humanoid:ChangeState(Enum.HumanoidStateType.Jumping) end)
end

local function DiveClick(btn)
	if not btn then return false end
	if typeof(firesignal) == "function" then
		pcall(function() firesignal(btn.Activated) end)
		pcall(function() firesignal(btn.MouseButton1Click) end)
		pcall(function() firesignal(btn.MouseButton1Down) end)
		pcall(function() firesignal(btn.MouseButton1Up) end)
		pcall(function() firesignal(btn.TouchTap) end)
		return true
	end
	return pcall(function()
		local pos = btn.AbsolutePosition + (btn.AbsoluteSize / 2)
		local inset = GuiService:GetGuiInset()
		VirtualInputManager:SendMouseButtonEvent(pos.X, pos.Y + inset.Y, 0, true, game, 0)
		VirtualInputManager:SendMouseButtonEvent(pos.X, pos.Y + inset.Y, 0, false, game, 0)
	end)
end

local DIVE_FALLBACK = {
	["High Dive Left"]  = "High Dive Right",
	["High Dive Right"] = "High Dive Left",
	["Dive Left"]       = "Dive Right",
	["Dive Right"]      = "Dive Left",
	["High Catch"]      = "High Dive Left",
	["Low Catch"]       = "Dive Left",
	["Front Dive"]      = "Reflex",
	["Reflex"]          = "Front Dive",
}

local function FindDiveButton(name)
	local button = FindButton(name)
	if button then return button end
	local alt = DIVE_FALLBACK[name]
	if alt then return FindButton(alt) end
	return nil
end

local function DiveTrackTouch(ball)
	if not ball or not Root then return end
	if (ball.Position - Root.Position).Magnitude < DIVE.BallTouchDist then
		DIVE.LastNearBall = tickFn()
	end
end

local function DiveHasBall(ball)
	if not ball or not Root then return false end
	if (ball.Position - Root.Position).Magnitude < DIVE.BallTouchDist then return true end
	if tickFn() - DIVE.LastNearBall < DIVE.PostTouchBlock then return true end
	return false
end

local function AnalyzeDive(ball)
	if not ball or not Root then return nil end
	if DiveHasBall(ball) then return nil end

	local vel = ball.AssemblyLinearVelocity
	local velMag = vel.Magnitude
	local rootPos = Root.Position
	local ballPos = ball.Position
	local dist = (ballPos - rootPos).Magnitude

	if velMag < math.max(DIVE.MinSpeed, Cfg.MinSpeed) then return nil end
	if velMag > Cfg.MaxSpeed then return nil end
	if dist > Cfg.DiveRange then return nil end
	if dist < DIVE.MinDist then return nil end

	local velH = Vector3.new(vel.X, 0, vel.Z)
	if velH.Magnitude < 3 then return nil end

	local ballDir = velH.Unit
	local toGK = Vector3.new(rootPos.X - ballPos.X, 0, rootPos.Z - ballPos.Z)
	if toGK.Magnitude < 1 then return nil end
	local dot = ballDir:Dot(toGK.Unit)
	if dot < DIVE.MinAlign then return nil end

	local t = math.min(dist / velMag, Cfg.DiveLook)
	local futPos = ballPos + (vel * t)

	local delta = futPos - rootPos
	local deltaH = Vector3.new(delta.X, 0, delta.Z)
	local dirDelta = (deltaH.Magnitude > 0.1) and deltaH.Unit or Vector3.new(0, 0, -1)

	local camera = Workspace.CurrentCamera
	local camRight = camera and camera.CFrame.RightVector or Vector3.new(1, 0, 0)
	local right = Vector3.new(camRight.X, 0, camRight.Z)
	if right.Magnitude < 0.1 then right = Vector3.new(1, 0, 0) end
	right = right.Unit

	local side = dirDelta:Dot(right)
	local height = math.max(ballPos.Y - rootPos.Y, futPos.Y - rootPos.Y)
	local isHigh = height > Cfg.DiveHigh

	local action, jump
	if dist < 6 and velMag > 50 then
		action, jump = "Reflex", true
	elseif math.abs(side) > Cfg.DiveSide then
		local sideName = side < 0 and "Left" or "Right"
		if isHigh then
			action, jump = "High Dive " .. sideName, true
		else
			action, jump = "Dive " .. sideName, false
		end
	else
		if isHigh then
			action, jump = "High Catch", true
		else
			action, jump = "Front Dive", false
		end
	end

	return {
		Action = action,
		Jump = jump,
		Side = side,
		Height = height,
		Distance = dist,
		Speed = velMag,
		Dot = dot,
		Ball = ball,
	}
end

local function ExecuteDive(info)
	if not info or not info.Action then return end

	local isSideDive = info.Action:find("Left") or info.Action:find("Right")
	if Cfg.Mode == "Blatant" and isSideDive and info.Ball and Root then
		Root.CFrame = CFrame.new(info.Ball.Position) * (Root.CFrame - Root.CFrame.Position)
		Root.AssemblyLinearVelocity = Vector3.zero
		Root.AssemblyAngularVelocity = Vector3.zero
		FireCatch(info.Ball)
		if typeof(firetouchinterest) == "function" then
			pcall(function()
				firetouchinterest(Root, info.Ball, 0)
				firetouchinterest(Root, info.Ball, 1)
			end)
		end
		return
	end

	local button = FindDiveButton(info.Action)
	if not button then return end
	if button == DIVE.LastButton and tickFn() - DIVE.LastButtonTime < DIVE.BtnDebounce then return end

	if info.Jump then
		DiveJump()
		task.wait(0.02)
	end
	if info.Action == "Reflex" then BlockCatch(.4) end

	DiveClick(button)
	DIVE.LastButton = button
	DIVE.LastButtonTime = tickFn()
end

local function DiveStatusText()
	if not Cfg.AutoDive then return "Desligado" end
	local now = tickFn()
	if now < KickBlockedUntil then
		return string.format("Bloqueado (%.1fs)", KickBlockedUntil - now)
	end
	if now - DIVE.LastNearBall < DIVE.PostTouchBlock then return "Bola sua - livre" end
	return "Ativo"
end

local function BallIncoming(ball)
	if not ball or not Root then return false end
	local velocity = ball.AssemblyLinearVelocity
	local speed = velocity.Magnitude
	if speed <= 8 then return true end
	local toMe = (Root.Position - ball.Position).Unit
	return velocity.Unit:Dot(toMe) > -0.1
end

local function DoCatch(ball)
	if BallControlled or HasCaughtThisTurn then return end
	if not ball or not Root then return end
	if tickFn() - LastCatch < Cfg.CatchCooldown then return end
	LastCatch = tickFn()
	HasCaughtThisTurn = true
	local localPos = Root.CFrame:PointToObjectSpace(ball.Position)
	local relY = localPos.Y
	if relY >= 1.2 then
		Press("High Catch")
	elseif relY >= -0.5 and relY < 1.2 then
		if ball.AssemblyLinearVelocity.Magnitude > 30 then
			if not Press("Reflex") then
				Press("High Catch")
			end
		else
			Press("High Catch")
		end
	else
		Press("Low Catch")
	end
	FireCatch(ball)
	if typeof(firetouchinterest) == "function" then
		pcall(function()
			firetouchinterest(Root, ball, 0)
			firetouchinterest(Root, ball, 1)
		end)
	end
end

local function MarkKick()
	if not Alive() then return end
	KickBlockedUntil = tickFn() + DIVE.KickCooldown
	DIVE.LastNearBall = tickFn()
	if Cfg.AutoCatch then BlockCatch(.4) end
end

local KICK_TOOL_WORDS = { "chute", "kick", "shoot", "bater", "toque", "poke", "bola", "ball",
	"luva", "glove", "dribl", "chap", "skill", "finta" }
local KICK_REMOTE_WORDS = { "chutar", "chute", "kick", "shoot", "bater", "toque" }

local function HookTool(tool)
	if not tool or not tool:IsA("Tool") then return end
	local name = tool.Name:lower()
	for _, w in ipairs(KICK_TOOL_WORDS) do
		if name:find(w, 1, true) then
			pcall(function() table.insert(DIVE.Conns, tool.Activated:Connect(MarkKick)) end)
			return
		end
	end
end

local function HookRemote(v)
	if not v:IsA("RemoteEvent") then return end
	local name = v.Name:lower()
	for _, w in ipairs(KICK_REMOTE_WORDS) do
		if name:find(w, 1, true) then
			pcall(function() table.insert(DIVE.Conns, v.OnClientEvent:Connect(MarkKick)) end)
			return
		end
	end
end

for _, v in ipairs(ReplicatedStorage:GetDescendants()) do HookRemote(v) end
table.insert(DIVE.Conns, ReplicatedStorage.DescendantAdded:Connect(HookRemote))

local function HookTools(container)
	if not container then return end
	for _, obj in ipairs(container:GetChildren()) do HookTool(obj) end
	container.ChildAdded:Connect(function(obj)
		task.wait(.1)
		HookTool(obj)
	end)
end

HookTools(Player:FindFirstChild("Backpack"))
Player.CharacterAdded:Connect(function(char)
	task.wait(.5)
	HookTools(Player:FindFirstChild("Backpack"))
	for _, obj in ipairs(char:GetChildren()) do HookTool(obj) end
	char.ChildAdded:Connect(function(obj)
		task.wait(.1)
		HookTool(obj)
	end)
end)

local function ApplyBigFoot()
	if not Character then return end
	local limbNames = {"Right Foot", "Left Foot", "Right Lower Leg", "Left Lower Leg", "RightLeg", "LeftLeg"}
	local multiplier = 1 + (Cfg.HitboxSize - 1) * 0.8
	for _, limbName in ipairs(limbNames) do
		local limb = Character:FindFirstChild(limbName)
		if limb and limb:IsA("BasePart") then
			if Cfg.ReachActive then
				if not limb:FindFirstChild("OriginalLimbSize") then
					local orig = Instance.new("Vector3Value")
					orig.Name = "OriginalLimbSize"
					orig.Value = limb.Size
					orig.Parent = limb
				end
				local origSize = limb:FindFirstChild("OriginalLimbSize").Value
				limb.Size = origSize * multiplier
				limb.CanCollide = false
			else
				if limb:FindFirstChild("OriginalLimbSize") then
					limb.Size = limb:FindFirstChild("OriginalLimbSize").Value
				end
			end
		end
	end
end

local function UpdateReachOrb()
	if not Root or not Character then return end
	if not Cfg.ReachActive then
		ApplyBigFoot()
		local oldOrb = Root:FindFirstChild("GKReachOrb")
		if oldOrb then oldOrb:Destroy() end
		return
	end
	ApplyBigFoot()
	local orb = Root:FindFirstChild("GKReachOrb")
	if not orb then
		orb = Instance.new("SelectionSphere")
		orb.Name = "GKReachOrb"
		orb.Color3 = Color3.fromRGB(0, 255, 0)
		orb.Adornee = Root
		orb.Parent = Root
	end
	orb.Transparency = (10 - Cfg.OrbVisual) / 10
end

-- ===== OTIMIZADOR DE LAG =====
local LAG = { Gen = 0, Orig = {}, Quality = nil, Conn = nil }
local LAG_LEVEL = { Leve = 1, Medio = 2, Maximo = 3 }
local LAG_EFFECTS = { BloomEffect = true, SunRaysEffect = true, DepthOfFieldEffect = true, BlurEffect = true }
local LAG_EMIT = { ParticleEmitter = true, Trail = true, Beam = true, Smoke = true, Fire = true, Sparkles = true }

function LAG.Set(inst, prop, value)
	local rec = LAG.Orig[inst]
	if not rec then
		rec = {}
		LAG.Orig[inst] = rec
	end
	if rec[prop] == nil then
		local ok, old = pcall(function() return inst[prop] end)
		if ok then rec[prop] = old end
	end
	pcall(function() inst[prop] = value end)
end

function LAG.Handle(obj, level)
	local cls = obj.ClassName
	if LAG_EMIT[cls] then
		LAG.Set(obj, "Enabled", false)
	elseif level >= 3 and obj:IsA("BasePart") and not obj:IsA("Terrain")
		and obj.Parent ~= PredictFolder and obj.Name ~= "NexusReachSphere" then
		LAG.Set(obj, "Material", Enum.Material.SmoothPlastic)
		LAG.Set(obj, "Reflectance", 0)
		LAG.Set(obj, "CastShadow", false)
	end
end

function LAG.Restore()
	LAG.Gen = LAG.Gen + 1
	if LAG.Conn then
		pcall(function() LAG.Conn:Disconnect() end)
		LAG.Conn = nil
	end
	local orig = LAG.Orig
	LAG.Orig = {}
	for inst, props in pairs(orig) do
		if inst.Parent then
			for prop, val in pairs(props) do
				pcall(function() inst[prop] = val end)
			end
		end
	end
	if LAG.Quality ~= nil then
		pcall(function() settings().Rendering.QualityLevel = LAG.Quality end)
		LAG.Quality = nil
	end
end

function LAG.Apply(levelName)
	LAG.Restore()
	local level = LAG_LEVEL[levelName] or 2
	local gen = LAG.Gen

	-- nivel 1: sombras, efeitos de tela e agua
	pcall(function()
		LAG.Set(Lighting, "GlobalShadows", false)
		for _, e in ipairs(Lighting:GetChildren()) do
			if LAG_EFFECTS[e.ClassName] and e.Name ~= "NexusKeyBlur" and e.Name ~= "NexusLoadBlur" then
				LAG.Set(e, "Enabled", false)
			end
		end
	end)
	pcall(function()
		local terrain = Workspace:FindFirstChildOfClass("Terrain")
		if terrain then
			LAG.Set(terrain, "WaterWaveSize", 0)
			LAG.Set(terrain, "WaterWaveSpeed", 0)
			LAG.Set(terrain, "WaterReflectance", 0)
			LAG.Set(terrain, "Decoration", false)
		end
	end)

	if level < 2 then
		LAG.Report(1, true)
		return
	end

	-- nivel 2: particulas/rastros e qualidade grafica minima
	pcall(function()
		LAG.Quality = settings().Rendering.QualityLevel
		settings().Rendering.QualityLevel = Enum.QualityLevel.Level01
	end)
	LAG.Conn = Workspace.DescendantAdded:Connect(function(obj)
		if LAG.Gen == gen then LAG.Handle(obj, level) end
	end)
	task.spawn(function()
		local all = Workspace:GetDescendants()
		local total = math.max(#all, 1)
		for n, obj in ipairs(all) do
			if LAG.Gen ~= gen or not Alive() then return end
			LAG.Handle(obj, level)
			if n % 400 == 0 then
				LAG.Report(n / total, false)
				task.wait()
			end
		end
		LAG.Report(1, true)
	end)
end

-- tela "Nexus otimizando"
function LAG.HideScreen()
	local scr = LAG.Screen
	LAG.Screen = nil
	if scr and scr.Gui then pcall(function() scr.Gui:Destroy() end) end
end

function LAG.Report(frac, done)
	local scr = LAG.Screen
	if not scr then return end
	scr.Target = frac
	if done then scr.Done = true end
end

function LAG.ShowScreen(levelName)
	LAG.HideScreen()
	local C_HI, C_GOLD, C_DARK = Color3.fromHex("#ffffff"), Color3.fromHex("#d9d9d9"), Color3.fromHex("#0e0e0e")

	local gui = Instance.new("ScreenGui")
	gui.Name = "NexusOptimize"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 200
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	local okParent = pcall(function()
		local h = gethui and gethui()
		gui.Parent = h or CoreGui
	end)
	if not okParent or not gui.Parent then gui.Parent = PlayerGui end

	local dim = Instance.new("Frame")
	dim.Size = UDim2.fromScale(1, 1)
	dim.BackgroundColor3 = Color3.fromRGB(0, 0, 0)
	dim.BackgroundTransparency = 0.35
	dim.BorderSizePixel = 0
	dim.Active = true
	dim.Parent = gui

	local card = Instance.new("CanvasGroup")
	card.AnchorPoint = Vector2.new(0.5, 0.5)
	card.Position = UDim2.fromScale(0.5, 0.5)
	card.Size = UDim2.fromOffset(280, 128)
	card.BackgroundColor3 = C_DARK
	card.BorderSizePixel = 0
	card.Parent = gui
	local cc = Instance.new("UICorner") cc.CornerRadius = UDim.new(0, 14) cc.Parent = card
	local cs = Instance.new("UIStroke") cs.Color = C_GOLD cs.Thickness = 1.5 cs.Transparency = 0.3 cs.Parent = card

	local title = Instance.new("TextLabel")
	title.Size = UDim2.new(1, 0, 0, 34)
	title.Position = UDim2.fromOffset(0, 14)
	title.BackgroundTransparency = 1
	title.Text = "NEXUS HUB"
	title.TextColor3 = C_HI
	title.TextSize = 24
	title.Font = Enum.Font.GothamBold
	title.Parent = card
	local tg = Instance.new("UIGradient")
	tg.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.fromHex("#ffffff")),
		ColorSequenceKeypoint.new(0.55, Color3.fromHex("#d9d9d9")),
		ColorSequenceKeypoint.new(1, Color3.fromHex("#555555")),
	})
	tg.Rotation = 90
	tg.Parent = title

	local sub = Instance.new("TextLabel")
	sub.Size = UDim2.new(1, 0, 0, 18)
	sub.Position = UDim2.fromOffset(0, 52)
	sub.BackgroundTransparency = 1
	sub.Text = "Otimizando o jogo... (" .. tostring(levelName) .. ")"
	sub.TextColor3 = Color3.fromHex("#bfbfbf")
	sub.TextSize = 12
	sub.Font = Enum.Font.GothamMedium
	sub.Parent = card

	local track = Instance.new("Frame")
	track.Size = UDim2.new(1, -40, 0, 10)
	track.Position = UDim2.fromOffset(20, 84)
	track.BackgroundColor3 = Color3.fromHex("#1d1d1d")
	track.BorderSizePixel = 0
	track.Parent = card
	local tc = Instance.new("UICorner") tc.CornerRadius = UDim.new(0, 5) tc.Parent = track
	local ts = Instance.new("UIStroke") ts.Color = C_GOLD ts.Thickness = 1 ts.Transparency = 0.6 ts.Parent = track

	local fill = Instance.new("Frame")
	fill.Size = UDim2.new(0, 0, 1, 0)
	fill.BackgroundColor3 = Color3.fromHex("#d9d9d9")
	fill.BorderSizePixel = 0
	fill.Parent = track
	local fc = Instance.new("UICorner") fc.CornerRadius = UDim.new(0, 5) fc.Parent = fill

	local pct = Instance.new("TextLabel")
	pct.Size = UDim2.new(1, 0, 0, 18)
	pct.Position = UDim2.fromOffset(0, 98)
	pct.BackgroundTransparency = 1
	pct.Text = "0%"
	pct.TextColor3 = C_GOLD
	pct.TextSize = 11
	pct.Font = Enum.Font.GothamBold
	pct.Parent = card

	local scr = { Gui = gui, Target = 0, Shown = 0, Done = false, Start = tickFn() }
	LAG.Screen = scr

	task.spawn(function()
		while Alive() and LAG.Screen == scr do
			local elapsed = tickFn() - scr.Start
			local minFrac = math.clamp(elapsed / 1.4, 0, 1)
			local goal = scr.Done and 1 or math.min(scr.Target, 0.95)
			goal = math.min(goal, minFrac)
			scr.Shown = scr.Shown + (goal - scr.Shown) * 0.2
			fill.Size = UDim2.new(math.clamp(scr.Shown, 0, 1), 0, 1, 0)
			pct.Text = math.floor(scr.Shown * 100 + 0.5) .. "%"
			if (scr.Done and minFrac >= 1 and scr.Shown > 0.98) or elapsed > 20 then break end
			task.wait()
		end
		if LAG.Screen ~= scr then return end
		fill.Size = UDim2.new(1, 0, 1, 0)
		pct.Text = "100%"
		sub.Text = "Pronto! Jogo otimizado (" .. tostring(levelName) .. ")"
		task.wait(0.6)
		if LAG.Screen ~= scr then return end
		pcall(function()
			TweenService:Create(card, TweenInfo.new(0.35), { GroupTransparency = 1 }):Play()
			TweenService:Create(dim, TweenInfo.new(0.35), { BackgroundTransparency = 1 }):Play()
		end)
		task.wait(0.4)
		if LAG.Screen == scr then LAG.HideScreen() end
	end)
end

function LAG.Run(levelName)
	LAG.ShowScreen(levelName)
	LAG.Apply(levelName)
end

-- ===== REACH (raio de toque) =====
local RV = { Ball = nil, LastScan = 0, LastTouch = 0, Sphere = nil }

local function ReachSphereUpdate()
	if not Cfg.ReachOn or not Cfg.ReachSphere or not Root or not Root.Parent then
		if RV.Sphere then pcall(function() RV.Sphere:Destroy() end) RV.Sphere = nil end
		return
	end
	if not RV.Sphere or not RV.Sphere.Parent then
		local sp = Instance.new("Part")
		sp.Name = "NexusReachSphere"
		sp.Shape = Enum.PartType.Ball
		sp.Anchored = true
		sp.CanCollide = false
		sp.CanTouch = false
		sp.CanQuery = false
		sp.CastShadow = false
		sp.Transparency = 0.8
		sp.Material = Enum.Material.ForceField
		sp.Color = Color3.fromHex("#d9d9d9")
		sp.Parent = Workspace
		RV.Sphere = sp
	end
	local d = Cfg.ReachDist * 2
	RV.Sphere.Size = Vector3.new(d, d, d)
	RV.Sphere.Position = Root.Position
end

local function ReachStep()
	if not Root or not Root.Parent or not Character then return end
	local now = tickFn()
	if not RV.Ball or not RV.Ball.Parent or now - RV.LastScan > 0.25 then
		RV.Ball = GetBall()
		RV.LastScan = now
	end
	ReachSphereUpdate()

	local ball = RV.Ball
	if not ball or not ball.Parent then return end
	if BallControlled then return end
	if typeof(firetouchinterest) ~= "function" then return end
	if now - RV.LastTouch < 0.03 then return end
	RV.LastTouch = now

	local reach = Cfg.ReachDist
	local ballPos = ball.Position
	for _, part in ipairs(Character:GetChildren()) do
		if part:IsA("BasePart") and part.Name ~= "HumanoidRootPart"
			and (ballPos - part.Position).Magnitude <= reach then
			pcall(function()
				firetouchinterest(ball, part, 0)
				firetouchinterest(ball, part, 1)
			end)
		end
	end
end

local BCLast = 0
local function Start()
	if Connection then return end
	Connection = RunService.Heartbeat:Connect(function()
		UpdatePredict()
		local nowBC = tickFn()
		if nowBC - BCLast >= 0.1 then BCLast = nowBC CheckBallControl() end

		if Cfg.ReachActive and not BallControlled then
			local ball = GetBall()
			if ball then
				local dist = (ball.Position - Root.Position).Magnitude
				local reachRange = 4 + (Cfg.HitboxSize * 2.5)
				if dist <= reachRange then
					if typeof(firetouchinterest) == "function" then
						pcall(function()
							firetouchinterest(Root, ball, 0)
							firetouchinterest(Root, ball, 1)
						end)
					end
				end
			end
		end

		if Cfg.ReachOn then ReachStep() end

		if not Cfg.AutoDive and not Cfg.AutoCatch and not Cfg.AutoPosition then return end
		if not Root or not Root.Parent or not Humanoid or Humanoid.Health <= 0 then return end

		local ball = GetBall()
		if not ball then
			if Cfg.AutoPosition then pcall(function() Humanoid:Move(Vector3.zero, false) end) end
			return
		end

		if Cfg.AutoPosition then
			local distance = (ball.Position - Root.Position).Magnitude
			if distance <= 35 then
				local lead = math.clamp(distance / math.max(ball.AssemblyLinearVelocity.Magnitude, 1), 0.08, 0.3)
				local predicted = ball.Position + ball.AssemblyLinearVelocity * lead
				local target = Vector3.new(predicted.X, Root.Position.Y, predicted.Z)
				local offset = target - Root.Position
				local horizontal = Vector3.new(offset.X, 0, offset.Z)
				if horizontal.Magnitude > 1.25 then
					pcall(function() Humanoid:Move(horizontal.Unit, false) end)
				else
					pcall(function() Humanoid:Move(Vector3.zero, false) end)
				end
			else
				pcall(function() Humanoid:Move(Vector3.zero, false) end)
			end
		end

		DiveTrackTouch(ball)

		if Cfg.AutoCatch and Cfg.AutoDive and not BallControlled and not HasCaughtThisTurn and not CatchBlocked() then
			local distance = (ball.Position - Root.Position).Magnitude
			local speed = ball.AssemblyLinearVelocity.Magnitude
			if distance >= 1 and distance <= Cfg.CatchRange
				and speed >= Cfg.MinSpeed and speed <= Cfg.MaxSpeed
				and BallIncoming(ball) then
				DoCatch(ball)
				return
			end
		end

		if not Cfg.AutoDive then return end
		local now = tickFn()
		if now < KickBlockedUntil then return end
		if now - LastDive < Cfg.DiveCD then return end

		local info = AnalyzeDive(ball)
		if not info then return end
		LastDive = now
		task.spawn(ExecuteDive, info)
	end)
end

local function Stop()
	if Connection then
		Connection:Disconnect()
		Connection = nil
	end
	ClearPredict()
end


local SkyState = {Orig = nil, Atmos = nil, Clouds = nil, Post = {}}

local function ForceSky(assetId)
	for _, obj in pairs(Workspace:GetDescendants()) do
		if obj:IsA("BasePart") or obj:IsA("Model") then
			local n = string.lower(obj.Name)
			if (string.find(n, "sky") or string.find(n, "dome") or string.find(n, "ceu") or string.find(n, "atmosphere"))
				and not string.find(n, "nexus") then
				pcall(function() obj:Destroy() end)
			end
		end
	end
	for _, child in pairs(Lighting:GetChildren()) do
		if child:IsA("Sky") then
			if not SkyState.Orig then SkyState.Orig = child:Clone() end
			child:Destroy()
		elseif child:IsA("Atmosphere") then
			if not SkyState.Atmos then SkyState.Atmos = child:Clone() end
			child:Destroy()
		elseif child:IsA("Clouds") then
			if not SkyState.Clouds then SkyState.Clouds = child:Clone() end
			child:Destroy()
		elseif child:IsA("PostEffect") and child.Name ~= "NexusKeyBlur" and child.Name ~= "NexusLoadBlur" then
			table.insert(SkyState.Post, child:Clone())
			child:Destroy()
		end
	end
	local loaded = false
	pcall(function()
		local objects = game:GetObjects("rbxassetid://" .. tostring(assetId))
		for _, v in pairs(objects) do
			if v:IsA("Sky") then v.Name = "NexusSky" v.Parent = Lighting loaded = true end
		end
	end)
	if not loaded then
		local s = Instance.new("Sky")
		s.Name = "NexusSky"
		local url = "rbxassetid://" .. tostring(assetId)
		s.SkyboxBk = url s.SkyboxDn = url s.SkyboxFt = url
		s.SkyboxLf = url s.SkyboxRt = url s.SkyboxUp = url
		s.Parent = Lighting
	end
end

local function RestaurarSky()
	for _, child in pairs(Lighting:GetChildren()) do
		if child:IsA("Sky") or child.Name == "NexusSky" then child:Destroy() end
	end
	if SkyState.Orig   then local c = SkyState.Orig:Clone()   c.Parent = Lighting SkyState.Orig   = nil end
	if SkyState.Atmos  then local c = SkyState.Atmos:Clone()  c.Parent = Lighting SkyState.Atmos  = nil end
	if SkyState.Clouds then local c = SkyState.Clouds:Clone() c.Parent = Lighting SkyState.Clouds = nil end
	for _, e in ipairs(SkyState.Post) do if e then e:Clone().Parent = Lighting end end
	SkyState.Post = {}
end

local KeyWindow = nil
local KeyShowing = false
local ShowKeySystem

ShowKeySystem = function()
	if KeyShowing then return end
	KeyShowing = true
	if KeyWindow then pcall(function() KeyWindow:Destroy() end) KeyWindow = nil end
	FreshWindUI("NexusKeys")
	AddKeyBlur()
	task.wait(0.4)

	KeyWindow = WindUI:CreateWindow({
		Title = "NEXUS HUB",
		Author = "Sistema de Key",
		Size = FitSize(480, 420),
		Theme = "Dark",
		HasOutline = false,
		Transparent = true,
	})

	AddTag(KeyWindow, { Title = "NEXUS HUB", Color = Color3.fromHex("#d9d9d9"), Radius = 6 })
	PolishWindow(KeyWindow)

	local KeyTab = AddTab(KeyWindow, { Title = "Key", Border = true })
	if not KeyTab then KeyShowing = false return end

	AddSection(KeyTab, { Title = "Bem-vindo, General" })

	AddParagraph(KeyTab, {
		Title = "Acesso ao Hub",
		Desc = "Insira sua key para desbloquear o hub.\nCada key fica ativa por 24 horas.\n\ndiscord.gg/BkwDjRB4w",
	})

	local StatusLabel = AddParagraph(KeyTab, {
		Title = "Status",
		Desc = "Aguardando sua key...",
	})

	local enteredKey = ""
	local busy = false

	local function ValidateAndOpen(key)
		if busy then return end
		key = tostring(key or "")
		key = key:gsub("^%s+", "")
		key = key:gsub("%s+$", "")

		if CheckKey(key) then
			busy = true
			if writefile then
				pcall(writefile, SAVE_FILE, key)
				SaveKeyTime()
			end

			SetParagraph(StatusLabel, "Key Valida", "Bem-vindo ao NEXUS HUB! Abrindo o hub...")
			Notify({ Title = "Key Valida", Content = "Bem-vindo ao NEXUS HUB!", Duration = 3 })

			RemoveBlur()

			task.spawn(function()
				task.wait(0.4)
				pcall(function()
					if KeyWindow then
						KeyWindow:Destroy()
						KeyWindow = nil
					end
				end)
				KeyShowing = false
				ShowLoading()
				task.wait(0.5)
				pcall(function()
					if _G.NexusLoadHub then _G.NexusLoadHub() end
				end)
				task.wait(0.4)
				HideLoading()
			end)
		else
			SetParagraph(StatusLabel, "Key Invalida", "Verifique e tente novamente. Pegue sua key no Discord.")
			Notify({ Title = "Key Invalida", Content = "Verifique e tente novamente.", Duration = 4 })
		end
	end

	AddSection(KeyTab, { Title = "Autenticacao" })

	AddInput(KeyTab, {
		Title = "Sua Key",
		Desc = "Cole a key de acesso aqui:",
		Value = "",
		Placeholder = "Cole sua key aqui...",
		Callback = function(v) enteredKey = v end,
	})

	AddButton(KeyTab, {
		Title = "Verificar e Entrar",
		Desc = "Valida sua key e abre o hub",
		Callback = function() ValidateAndOpen(enteredKey) end,
	})

	AddButton(KeyTab, {
		Title = "Copiar link do Discord",
		Desc = "Copia o convite para a area de transferencia",
		Callback = function()
			local ok = false
			if setclipboard then ok = pcall(setclipboard, "discord.gg/BkwDjRB4w") end
			Notify({
				Title = "Discord",
				Content = ok and "Link copiado!" or "discord.gg/BkwDjRB4w",
				Duration = 3,
				Icon = ok and "check" or "info",
			})
		end,
	})

	AddSection(KeyTab, { Title = "Informacoes" })

	AddParagraph(KeyTab, {
		Title = "Duracao",
		Desc = "Sua key e valida por 24 horas apos a validacao.\nDepois disso, pegue uma nova no Discord.",
	})

	AddParagraph(KeyTab, {
		Title = "Creditos",
		Desc = "Creditos: Angel e PH\nDiscord: discord.gg/BkwDjRB4w",
	})

end

-- ===== VIP NEXUS (funcoes importadas) =====
_G.NexusVIP = (function()
local plrs, rs = cloneref(game:GetService("Players")), cloneref(game:GetService("RunService"))
local ws, rep = cloneref(game:GetService("Workspace")), cloneref(game:GetService("ReplicatedStorage"))
local hs, lp = cloneref(game:GetService("HttpService")), plrs.LocalPlayer
local up, flat = Vector3.yAxis, Vector3.new(1, 0, 1)

local md = {
	r = { on = false, vis = false, a = 0.8, c = Color3.new() },
	b = { on = false, vis = false, a = 0.8, c = Color3.new() },
	g = { dive = false, catch = false },
	l = { on = false },
	p = { on = false, v = "pc" },
	s = { on = false },
	f = { on = false },
	a = { on = false, n = "" },
	v = { on = false, c = Color3.new(1, 1, 1) },
}
local cons, arm, lmb, bls = {}, {}, {}, {}
local chr, hrp, hum, ico
local near, isb, sync
local startw, startb
local bag, tm, held, owner
local press, start, keeper, jumping

local function oops(e) warn("erro: " .. (string.gsub(tostring(e), "^.-:%d+: ", ""))) end
local function rnd() return string.lower(string.sub((string.gsub(hs:GenerateGUID(false), "-", "")), 1, math.random(6, 12))) end

do
	local tsz, traps = Vector3.new(2.5, 2.5, 2.5), {}
	local gid = "^%x%x%x%x%x%x%x%x%-%x%x%x%x%-%x%x%x%x%-%x%x%x%x%-%x%x%x%x%x%x%x%x%x%x%x%x$"

	local function fake(o)
		for k in traps do
			if o:GetAttribute(k) ~= nil then return true end
		end
		return false
	end

	isb = function(o) return o.Parent ~= nil and o.Size == tsz and not o.Anchored and o:FindFirstChild("Owner") ~= nil and not fake(o) end

	local function addb(o)
		if o.Name ~= "TPS" or not o:IsA("BasePart") then return end
		for k, v in o:GetAttributes() do
			if type(v) == "string" and string.match(k, gid) and string.match(v, gid) then traps[k] = true end
		end
		bls[o] = true
	end

	local function watch(o)
		addb(o)
		if not (o:IsA("Folder") or o:IsA("Model")) or o:FindFirstChildOfClass("Humanoid") then return end
		for _, c in o:GetChildren() do addb(c) end
		cons[#cons + 1] = o.ChildAdded:Connect(addb)
	end

	startw = function()
		for _, o in ws:GetChildren() do watch(o) end
		cons[#cons + 1] = ws.ChildAdded:Connect(watch)
	end

	local nat, nb = 0

	near = function()
		local now = os.clock()
		if nb and now - nat < 0.1 and nb.Parent and not nb.Anchored then return nb end
		nb, nat = nil, now
		if not hrp then return end
		local pos, best = hrp.Position, math.huge
		for b in bls do
			if not b.Parent then
				bls[b] = nil
			elseif isb(b) then
				local d = (b.Position - pos).Magnitude
				if d < best then nb, best = b, d end
			end
		end
		return nb
	end
end

do
	local tmm, tml

	bag = function() return lp:FindFirstChildOfClass("Backpack") end

	tm = function()
		local bp = bag()
		local m = bp and bp:FindFirstChild("ToolManagement")
		if m ~= tmm then tmm, tml = m, m and require(m) end
		return tml
	end

	held = function()
		local ra = chr and chr:FindFirstChild("Right Arm")
		return ra ~= nil and ra:FindFirstChild("handsOn") ~= nil
	end

	owner = function(b)
		local o = b:FindFirstChild("Owner")
		return o and o.Value
	end

	start = function()
		local st = lp.PlayerGui:FindFirstChild("Start")
		return st, st and st:FindFirstChild("ImageLabel")
	end

	press = function(name)
		local _, il = start()
		local btn = il and il:FindFirstChild(name)
		if btn then firesignal(btn.MouseButton1Down) end
	end

	keeper = function()
		local bp = bag()
		return (bp and bp:FindFirstChild("GK") or chr and chr:FindFirstChild("GK")) ~= nil
	end

	jumping = function()
		local bp = bag()
		local mm = bp and bp:FindFirstChild("Module_Management")
		local j = mm and mm:FindFirstChild("Jumping")
		return j ~= nil and j.Value
	end
end

-- reach
local rch = {}
do
	local run, co, sp, sv = coroutine.running, rep:FindFirstChild("ChangeOwner"), {}, {}
	local real, wr = setmetatable({}, { __mode = "k" }), setmetatable({}, { __mode = "k" })
	local oi, onc, orb, cb
	local tg, lb, pown
	local last, kick, snd, clm = 0, 0, 0, 0
	local lost, lt, lr = 0, 0, 0

	local function hk(on)
		if on == (oi ~= nil) then return end
		if not on then
			hookmetamethod(game, "__index", oi)
			hookmetamethod(game, "__namecall", onc)
			oi, onc = nil, nil
			return
		end
		local idx, nc
		idx = hookmetamethod(game, "__index", newcclosure(function(self, k)
			if k ~= "Position" or not sp[self] or real[run()] or checkcaller() then return idx(self, k) end
			local b = tg
			if b then return b.Position end
			return idx(self, k)
		end))
		nc = hookmetamethod(game, "__namecall", newcclosure(function(self, ...)
			local m = getnamecallmethod()
			if m ~= "FireServer" and m ~= "GetPartBoundsInBox" or checkcaller() then return nc(self, ...) end
			if m == "FireServer" then
				if (...) ~= "BallSound" then return nc(self, ...) end
				local now = os.clock()
				if now - snd < 0.35 then return end
				snd = now
				return nc(self, ...)
			end
			local res, b = nc(self, ...), tg
			if not b or #res > 0 then return res end
			local _, _, prm = ...
			if typeof(prm) == "OverlapParams" and table.find(prm.FilterDescendantsInstances, b) then return { b } end
			return res
		end))
		oi, onc = idx, nc
	end

	local function rc(f)
		local function w(...)
			local th = run()
			real[th] = true
			local res = table.pack(pcall(f, ...))
			real[th] = nil
			if not res[1] then error(res[2], 0) end
			return table.unpack(res, 2, res.n)
		end
		wr[w] = true
		return w
	end

	local function wrap(root)
		for _, s in root:GetDescendants() do
			if not s:IsA("LocalScript") then continue end
			local env = getsenv(s)
			local f = type(env) == "table" and rawget(env, "AddPowers")
			if type(f) == "function" and not wr[f] then
				sv[env] = f
				rawset(env, "AddPowers", rc(f))
			end
		end
	end

	local function crv(on)
		for env, f in sv do
			if wr[rawget(env, "AddPowers")] then rawset(env, "AddPowers", f) end
		end
		table.clear(sv)
		cb = nil
		if not on then return end
		cb = bag()
		if cb then wrap(cb) end
		if chr then wrap(chr) end
	end

	local function gap(b)
		local p, best = b.Position, math.huge
		for _, l in lmb do
			local d = (p - l.Position).Magnitude
			if d < best then best = d end
		end
		return best
	end

	local function pick(now, b)
		b = lb or b
		if not b or held() then return end
		local g, far = gap(b), true
		if md.r.on and md.r.sz then far = (b.Position - hrp.Position).Magnitude > md.r.sz end
		if md.b.on and md.b.sz then far = g > md.b.sz end
		if lb and g <= lr then far = false end
		if far then pown = nil end
		if far or g <= 2 then return end
		local own = owner(b)
		if own and own ~= lp and pown == lp then lost = now end
		pown = own
		if own and own ~= lp and (now - lost < 0.4 or b:FindFirstChild("ReactDecline")) then return end
		return b
	end

	local function draw(b)
		local m, at = md.r, hrp
		if md.b.on then m, at = md.b, b or hrp end
		if not (at and m.vis and m.sz) or m.a >= 1 then
			if orb.Parent then orb.Parent = nil end
			return
		end
		local s = m.sz * 2
		if orb.Size.X ~= s then orb.Size = Vector3.one * s end
		if orb.Transparency ~= m.a then orb.Transparency = m.a end
		if orb.Color ~= m.c then orb.Color = m.c end
		orb.CFrame = CFrame.new(at.Position)
		if not orb.Parent then orb.Parent = ws.CurrentCamera end
	end

	function rch.lend(b, till, r)
		if lb ~= b then lt = 0 end
		lb, lt, lr = b, math.max(lt, till), r
	end

	function rch.step(now, b)
		if orb then draw(b) end
		if lb and (now > lt or not lb.Parent or held()) then lb = nil end
		tg = (md.r.on or md.b.on or lb) and pick(now, b)
		if not tg then return hk(false) end
		if co and owner(tg) == nil and now - clm > 0.1 then
			clm = now
			co:FireServer(tg, "Tackle")
		end
		local t = tm()
		if not (t and t.GetUsing()) then return hk(false) end
		if bag() ~= cb then crv(true) end
		hk(true)
		local bv = tg:FindFirstChild(lp.Name)
		if bv and bv:IsA("BodyVelocity") and bv.Velocity.Magnitude >= 45 then kick = now end
		if now - last < 0.03 or now - kick < 0.6 then return end
		last = now
		for _, p in lmb do
			firetouchinterest(p, tg, 0)
			firetouchinterest(p, tg, 1)
		end
	end

	function rch.stop()
		tg, lb = nil, nil
		hk(false)
		crv(false)
	end

	function rch.sync()
		local on = md.r.on or md.b.on
		if on and not orb then
			orb = Instance.new("Part")
			orb.Name, orb.Shape, orb.Material = rnd(), Enum.PartType.Ball, Enum.Material.ForceField
			orb.Anchored, orb.CanCollide, orb.CanTouch, orb.CanQuery, orb.CastShadow, orb.Massless = true, false, false, false, false, true
		elseif not on and orb then
			orb:Destroy()
			orb = nil
			rch.stop()
		end
	end

	function rch.bind()
		tg, cb = nil, nil
		table.clear(sp)
		if hrp then sp[hrp] = true end
		for _, p in lmb do sp[p] = true end
	end
end

local gl = {}
do
	local at, done, list, map = -9, false
	local op, rp = OverlapParams.new(), RaycastParams.new()
	op.FilterType, op.MaxParts = Enum.RaycastFilterType.Exclude, 300
	rp.FilterType, rp.RespectCanCollide = Enum.RaycastFilterType.Exclude, true

	local function aabb(p)
		local cf, s = p.CFrame, p.Size
		local r, u, l = cf.RightVector, cf.UpVector, cf.LookVector
		local e = Vector3.new(
			math.abs(r.X * s.X) + math.abs(u.X * s.Y) + math.abs(l.X * s.Z),
			math.abs(r.Y * s.X) + math.abs(u.Y * s.Y) + math.abs(l.Y * s.Z),
			math.abs(r.Z * s.X) + math.abs(u.Z * s.Y) + math.abs(l.Z * s.Z)
		) / 2
		return p.Position - e, p.Position + e
	end

	local function net(m, stad, anc, ap)
		local lo, hi
		for _, p in ws:GetPartBoundsInBox(CFrame.new(ap), Vector3.one * 50, op) do
			if p == anc or not p.CanCollide or p.Name == "TPS" or (p.Position - ap).Magnitude > 25 then continue end
			if not (p:IsDescendantOf(m) or stad and p:IsDescendantOf(stad)) then continue end
			local l, h = aabb(p)
			local e = h - l
			if e.X > 60 or e.Y > 60 or e.Z > 60 then continue end
			lo, hi = lo and lo:Min(l) or l, hi and hi:Max(h) or h
		end
		return lo, hi
	end

	local function mouth(lo, hi, mid, skip)
		local c = (lo + hi) / 2
		local n, line, hw
		if math.abs(mid.X - c.X) > math.abs(mid.Z - c.Z) then
			local s = c.X > mid.X and 1 or -1
			n, line, hw = Vector3.new(s, 0, 0), Vector3.new(s > 0 and lo.X or hi.X, lo.Y, c.Z), (hi.Z - lo.Z) / 2
		else
			local s = c.Z > mid.Z and 1 or -1
			n, line, hw = Vector3.new(0, 0, s), Vector3.new(c.X, lo.Y, s > 0 and lo.Z or hi.Z), (hi.X - lo.X) / 2
		end
		rp.FilterDescendantsInstances = skip
		local hit = ws:Raycast(line - n * 4 + Vector3.new(0, 12, 0), Vector3.new(0, -30, 0), rp)
		return { c = line, n = n, r = n:Cross(up), hw = hw, top = hi.Y, floor = hit and hit.Position.Y or lo.Y }
	end

	local function cmap()
		local v = rep:FindFirstChild("WorkspaceStadiumMap")
		return v and ws:FindFirstChild("WorkspaceStadiumMap" .. v.Value) or ws:FindFirstChild("WorkspaceStadiumMap")
	end

	local function piv(o) return o:IsA("Model") and o:GetPivot().Position or o.Position end

	local function build()
		local m = cmap()
		map, list, done = m, nil, false
		if not m then return end
		local a, b = m:FindFirstChild("Goal1"), m:FindFirstChild("Goal2")
		if not (a and b) then a, b = m:FindFirstChild("Team1"), m:FindFirstChild("Team2") end
		if not (a and b) then return end
		local skip = { ws.CurrentCamera, ws:FindFirstChild("WorkspaceCharacters") }
		op.FilterDescendantsInstances = skip
		local stad = ws:FindFirstChild("WorkspaceStadiumFolder")
		local pa, pb = piv(a), piv(b)
		local alo, ahi = net(m, stad, a, pa)
		local blo, bhi = net(m, stad, b, pb)
		if not (alo and blo) then return end
		local mid = (pa + pb) / 2
		list, done = { mouth(alo, ahi, mid, skip), mouth(blo, bhi, mid, skip) }, true
	end

	function gl.own(pos)
		local now = os.clock()
		if now - at > 2 then
			at = now
			if not done or cmap() ~= map then build() end
		end
		if not list then return end
		local bd, best = 75
		for _, g in list do
			local d = (pos - g.c).Magnitude
			if d < bd then best, bd = g, d end
		end
		return best
	end
end

-- auto dive (dive e pulo calibrei se o jogo atualizar e mudar nels tem q mexer dnv)
local gk = {}
do
	local k = {
		mid = 0.3, depth = 2.3, slide = 0.08, front = 8, lane = 1.5, lowy = 0.26, highup = 3.1, highvy = 3.5,
		airvy = 2.25, lift = 0.3, jv = 53.5, jg = 98.1, creach = 2.2, clead = 0.16, startup = 1 / 60,
	}
	local nrm, cls = { speed = 32, dur = 0.7, lag = 0 }, { speed = 30, dur = 0.45, lag = 0.065 }
	local pose = { 0, -3.1, 2.1, 0.3, -3.3, 2.1, 0.45, -2.9, 3, 0.6, -2.2, 2.8 }
	local drag = math.exp(-0.115 / 60)
	local mvs = {
		BodyVelocity = true, BodyAngularVelocity = true, BodyThrust = true, BodyPosition = true,
		LinearVelocity = true, AngularVelocity = true, VectorForce = true,
	}
	local pt, px, py = table.create(130, 0), table.create(130, 0), table.create(130, 0)
	local pz, qy = table.create(130, 0), table.create(130, 0)
	local sm = { n = 0, on = false }
	local fl = { hold = 0, ay = 0, cap = 0, lat = 0, fade = 0, unsure = false, guess = false }
	local st = { rx = 0, rz = 0, lx = 0, lz = 0, h2 = 0, air = false, jump = false, cls = false, spec = nrm }
	local pk = { n = 0, jump = false, tau = 0, score = 0 }
	local bs = { n = 0, jump = false, tau = 0, te = 0, i = 0 }
	local trk, born = setmetatable({}, { __mode = "k" }), setmetatable({}, { __mode = "k" })
	local busy, free, last = 0, 0, 0
	local cc, cg, cbusy, cw = {}, 0, false

	local function grav(b)
		for _, c in b:GetChildren() do
			if c:IsA("BodyForce") and c.Name ~= "Curve" then return ws.Gravity - c.Force.Y / b:GetMass() end
		end
		return ws.Gravity
	end

	local function lsq(s, now, span, from, least)
		local n, sumt, sumv = 0, 0, Vector3.zero
		for j = 1, s.n do
			local i = (s.i - j) % 12 + 1
			local t = s.t[i]
			if t < from or now - t > span then break end
			n += 1
			sumt += t
			sumv += s.v[i]
		end
		if n < least then return end
		local mt, mv = sumt / n, sumv / n
		local num, den = Vector3.zero, 0
		for j = 1, n do
			local i = (s.i - j) % 12 + 1
			local d = s.t[i] - mt
			num += (s.v[i] - mv) * d
			den += d * d
		end
		if den < 1e-4 then return end
		return num / den
	end

	local function track(b, now)
		local v = b.AssemblyLinearVelocity
		local s = trk[b]
		if not s then
			s = {
				t = table.create(12, 0), v = table.create(12, Vector3.zero), n = 0, i = 0,
				kick = v.Magnitude > 15 and now - 1 / 60 or -9, seg = now, lt = now, lv = v,
				spin = 0, g = grav(b), gat = now,
			}
			trk[b] = s
		end
		local dt = now - s.lt
		if dt < 0.004 then return s end
		local guess = s.acc and s.lv + s.acc * dt or s.lv
		if dt > 0.1 then
			s.kick, s.spin, s.seg, s.n = v.Magnitude > 15 and now - 1 / 60 or -9, 0, now, 0
		elseif (v - guess).Magnitude > 12 + 60 * dt then
			local pv = s.lv
			if not (pv.Y < -4 and v.Y > 0 and (v * flat).Magnitude <= (pv * flat).Magnitude + 2) then s.kick, s.spin = now, 0 end
			s.seg, s.n = now, 0
		elseif s.seg < s.kick + 0.31 and now - s.kick >= 0.31 then
			s.seg = s.kick + 0.31
		end
		s.i = s.i % 12 + 1
		s.t[s.i], s.v[s.i] = now, v
		s.n = math.min(s.n + 1, 12)
		s.lt, s.lv = now, v
		if now - s.kick < 0.45 then
			local w = b.AssemblyAngularVelocity.Y
			if math.abs(w) > math.abs(s.spin) then s.spin = w end
		end
		if now - s.gat > 1 then s.g, s.gat = grav(b), now end
		s.acc, s.lift = lsq(s, now, 0.15, s.seg, 3), lsq(s, now, 0.07, math.max(s.seg, s.kick + 0.008), 2)
		return s
	end

	local function flight(b, s, now, v)
		local sp, age = (v * flat).Magnitude, now - s.kick
		fl.hold, fl.ay, fl.cap, fl.lat, fl.fade, fl.unsure, fl.guess, fl.bv = 0, 0, v.Y, 0, 0, false, false, nil
		local bv = b:FindFirstChildOfClass("BodyVelocity")
		if bv then
			born[bv] = born[bv] or now
			fl.hold, fl.bv = math.max(0.31 - (now - born[bv]), 0), bv
		elseif age < 0.31 then
			local a = s.lift
			fl.hold = (a and a.Y < -40) and 0 or 0.31 - age
			if not a then
				fl.unsure = true
			else
				fl.ay, fl.cap = a.Y, a.Y > 1 and math.max(v.Y, sp * 0.38) or v.Y
			end
		end
		if sp < 5 then return end
		local a = s.acc
		if fl.hold <= 0 and a and now - s.seg > 0.05 then
			local lat = a:Dot(v:Cross(up).Unit)
			if math.abs(lat) > 4 then fl.lat, fl.fade = lat, 40 end
		elseif math.abs(s.spin) > 20 and age < 1.5 then
			local f, m = s.spin > 0 and 2.5 or -3, b:GetMass()
			fl.lat = f * math.max(sp / 0.94 - 35 * math.max(age, 0.31), 0) / m
			fl.fade, fl.guess = math.abs(f) * 35 / m, true
		end
	end

	local function sim(b, s, now, floor, m, maxn, alt)
		local pos, vel = b.Position, b.AssemblyLinearVelocity
		flight(b, s, now, vel)
		local dt, gv = 1 / 60, Vector3.new(0, s.g, 0)
		local hold, lat, fade, bv = fl.hold, fl.lat, fl.fade, fl.bv
		local capy = alt and vel.Y or fl.cap
		local cap, hv
		if bv then
			local f, mass = bv.MaxForce, b:GetMass()
			cap, hv = Vector3.new(math.abs(f.X), math.abs(f.Y), math.abs(f.Z)) / mass, bv.Velocity
		end
		local d0, t = m and (pos - m.c):Dot(m.n), 0
		if not alt then sm.n, sm.on = 0, false end
		for i = 1, maxn do
			t += dt
			local nv
			if t <= hold then
				if hv then
					local need = (hv - vel) / dt + gv
					nv = vel + (Vector3.new(
						math.clamp(need.X, -cap.X, cap.X),
						math.clamp(need.Y, -cap.Y, cap.Y),
						math.clamp(need.Z, -cap.Z, cap.Z)
					) - gv) * dt
				else
					local vy = vel.Y
					if fl.ay > 0 and vy < capy then
						vy = math.min(vy + fl.ay * dt, capy)
					elseif fl.ay < 0 then
						vy += fl.ay * dt
					end
					nv = Vector3.new(vel.X, vy, vel.Z)
				end
			else
				local acc = -gv
				if lat ~= 0 then
					local side = vel:Cross(up)
					if side.Magnitude > 1e-3 then acc += side.Unit * lat end
					local drop = fade * dt
					lat = math.abs(lat) <= drop and 0 or lat - drop * math.sign(lat)
				end
				nv = vel + acc * dt
				if pos.Y <= floor + 0.05 then
					local h = math.sqrt(nv.X * nv.X + nv.Z * nv.Z)
					if h > 1e-3 then
						local f = math.max(h - (h > 24 and 31 or math.min(0.8 * h, 12)) * dt, 0) / h
						nv = Vector3.new(nv.X * f, nv.Y, nv.Z * f)
					end
				else
					nv = Vector3.new(nv.X * drag, nv.Y, nv.Z * drag)
				end
			end
			pos += (vel + nv) * (dt / 2)
			vel = nv
			if pos.Y < floor and vel.Y < 0 then
				local vy, f = -vel.Y * 0.61, math.max(1 + 0.009 * vel.Y, 0)
				pos = Vector3.new(pos.X, floor, pos.Z)
				vel = vy < 2 and Vector3.new(vel.X, 0, vel.Z) or Vector3.new(vel.X * f, vy, vel.Z * f)
			end
			if alt then
				qy[i] = pos.Y
				if i >= alt then return end
				continue
			end
			sm.n = i
			pt[i], px[i], py[i], pz[i] = t, pos.X, pos.Y, pos.Z
			if m then
				local d1 = (pos - m.c):Dot(m.n)
				if d0 < 0 and d1 >= 0 then
					local wide, high = bv and 0.6 or 0.8, bv and 0.3 or 0.5
					sm.on = math.abs((pos - m.c):Dot(m.r)) <= m.hw + wide and pos.Y <= m.top + high
					return
				end
				d0 = d1
			end
		end
	end

	local function line(b, m)
		local v = b.AssemblyLinearVelocity
		local vin = v:Dot(m.n)
		if vin >= 0.5 * (v * flat).Magnitude then return true end
		local off = b.Position - m.c
		return math.abs(off:Dot(m.r) - v:Dot(m.r) * off:Dot(m.n) / vin) <= m.hw + 0.8
	end

	local function yj(t) return math.max(k.jv * t - k.jg * t * t, 0) end

	local function fit(h, lo, hi) return math.min(h - lo, hi - h, st.h2 - lo, hi - st.h2) end

	local function body(r, tau)
		for i = 4, #pose, 3 do
			if tau <= pose[i] then
				local a = math.max(tau - pose[i - 3], 0) / (pose[i] - pose[i - 3])
				return r + pose[i - 2] + (pose[i + 1] - pose[i - 2]) * a, r + pose[i - 1] + (pose[i + 2] - pose[i - 1]) * a
			end
		end
		return r + pose[#pose - 1], r + pose[#pose]
	end

	local function low(tau, front)
		local r = k.lowy
		if st.cls and not front then
			local f = math.max(tau - 0.05, 0)
			r = math.max(2.5 - k.jg * f * f, -2)
		elseif st.air then
			r = (front and 0 or -3) + 1.5 * tau
		end
		return body(r, tau)
	end

	local function high(tau, base, tj)
		if st.cls and base > 0 then
			return body(math.max(base + 0.4 + (k.jv - 2 * k.jg * tj + 7.2) * tau - 93.75 * tau * tau, -2), tau)
		end
		if st.cls then
			local f = math.max(tau - 0.07, 0)
			return body(math.max(7.5 - k.jg * f * f, -2), tau)
		end
		if base > 0 then return body(base + k.lift + k.airvy * tau, tau) end
		if st.air then return body(k.airvy * tau, tau) end
		return body(k.highup + k.highvy * tau, tau)
	end

	local function try(btn, n, jump, tau, margin, cost, axis)
		if margin < -0.25 then return end
		local score = math.min(margin, 1) - cost
		if pk.btn and score <= pk.score then return end
		pk.btn, pk.n, pk.jump, pk.tau, pk.score, pk.axis = btn, n, jump, tau, score, axis
	end

	local function jcatch(te, h)
		local most, bt = -math.huge
		for tj = 0.1, 0.5, 0.04 do
			if tj > te then break end
			local y = yj(tj)
			local f = fit(h, y - 0.2, y + 3.9)
			if f > most then most, bt = f, tj end
		end
		if bt then try("High Catch", bt, true, math.max(bt - 0.2, 0), most, 0.4, nil) end
	end

	local function jdive(te, h, n, btn, axis, deep)
		for tj = 0.06, 0.27, 0.03 do
			for e = -k.slide, k.slide + 0.001, k.slide do
				local after = n + e
				if after >= 0 and tj + after <= te and after <= st.spec.dur + 0.05 then
					local lo, hi = high(after, yj(tj), tj)
					try(btn, tj + after, true, tj, math.min(fit(h, lo, hi), deep), 0.45 + 2 * math.abs(e), axis)
				end
			end
		end
	end

	local function opts(te, along, ahead, h)
		pk.btn = nil
		local spec = st.spec
		if math.sqrt(along * along + ahead * ahead) <= k.creach then
			local n = k.startup + k.clead
			if te >= n and te <= 0.5 then
				try("Low Catch", n, false, 0, fit(h, -3.2, 1.2), 0, nil)
				try("High Catch", n, false, 0, fit(h, -0.2, 3.9), 0.02, nil)
			end
			if st.jump and not st.cls and h > 3 then jcatch(te, h) end
		end
		if math.abs(along) <= k.lane and ahead > -1 and ahead <= k.front then
			local n = math.max(ahead - k.mid, 0) / nrm.speed
			if n <= te and n <= nrm.dur then
				local lo, hi = low(n, true)
				try("GK H", n, false, 0, fit(h, lo, hi), 0.12, "look")
			end
		end
		local side = math.abs(along)
		if math.abs(ahead) > k.depth or side < 1 then return end
		local n = spec.lag + math.max(side - k.mid, 0) / spec.speed
		if n > spec.dur then return end
		local left, deep = along < 0, k.depth - math.abs(ahead)
		local axis = left and "left" or "right"
		local lb, hb = left and "GK Z" or "GK C", left and "GK Z2" or "GK C2"
		for e = -k.slide, k.slide + 0.001, k.slide / 2 do
			local tau = n + e
			if tau >= 0 and tau <= te then
				local lo, hi = low(tau)
				try(lb, tau, false, 0, math.min(fit(h, lo, hi), deep), 0.1 + 2 * math.abs(e), axis)
				lo, hi = high(tau, 0)
				try(hb, tau, false, 0, math.min(fit(h, lo, hi), deep), 0.25 + 2 * math.abs(e), axis)
			end
		end
		if st.jump and h > 4 then jdive(te, h, n, hb, axis, deep) end
	end

	local function cut(b, upto)
		local own = owner(b)
		for _, p in plrs:GetPlayers() do
			if p == lp or p == own then continue end
			local c = p.Character
			local r = c and c:FindFirstChild("HumanoidRootPart")
			if not r then continue end
			local rp = r.Position
			for i = 2, upto - 1, 2 do
				local dx, dz = px[i] - rp.X, pz[i] - rp.Z
				if dx * dx + dz * dz <= 12.25 then
					local dy = py[i] - rp.Y
					if dy >= -2.5 and dy <= 7 then return true end
				end
			end
		end
		return false
	end

	local function camon(n)
		if n and n ~= cg then return end
		for _, c in cc do c:Enable() end
		table.clear(cc)
		if cw then
			cw:Disconnect()
			cw = nil
		end
	end

	local function camoff()
		camon()
		cg += 1
		for _, c in getconnections(rs.RenderStepped) do
			local f = c.Function
			if type(f) == "function" and not isexecutorclosure(f) and string.find(debug.info(f, "s"), ".Backpack.GK.", 1, true) then
				c:Disable()
				cc[#cc + 1] = c
			end
		end
		local cam, h = ws.CurrentCamera, hum
		cw = cam:GetPropertyChangedSignal("CameraSubject"):Connect(function()
			local s = cam.CameraSubject
			if s ~= h and s and chr and s:IsDescendantOf(chr) then cam.CameraSubject = h end
		end)
		return cg
	end

	local function go(btn, jump, tau, axis)
		busy = os.clock() + 0.9 + tau
		task.spawn(function()
			if jump and hum then hum:ChangeState(Enum.HumanoidStateType.Jumping) end
			if tau > 0 then
				local t0 = os.clock()
				repeat rs.Heartbeat:Wait() until os.clock() - t0 >= tau - 1 / 120
			end
			local r = hrp
			if not (r and hum and md.g.dive) or held() then return end
			local seen = {}
			for _, o in r:GetChildren() do
				if o:IsA("BodyVelocity") then seen[o] = true end
			end
			local t = tm()
			if axis and md.g.catch and t then
				t.CatchTheBall()
				task.delay(0.25, t.CatchTheBall)
				task.delay(0.5, t.CatchTheBall)
			end
			task.delay(1.9, camon, camoff())
			press(btn)
			if not axis then return end
			for _ = 1, 4 do
				for _, o in r:GetChildren() do
					if o:IsA("BodyVelocity") and not seen[o] then return end
				end
				rs.Heartbeat:Wait()
			end
			busy = os.clock() + 0.15
		end)
	end

	local function frame()
		local cf = hrp.CFrame
		local rv, lv = (cf.RightVector * flat).Unit, (cf.LookVector * flat).Unit
		local cgk = rep:FindFirstChild("ClassicGK")
		local grounded = hum.FloorMaterial ~= Enum.Material.Air
		st.rx, st.rz, st.lx, st.lz = rv.X, rv.Z, lv.X, lv.Z
		st.cls = cgk ~= nil and cgk.Value
		st.spec, st.air = st.cls and cls or nrm, not grounded
		st.jump = grounded and hum.JumpPower >= 30
		return grounded or jumping()
	end

	local function threat(m, now)
		local hit, be
		for o in bls do
			local v = o.AssemblyLinearVelocity
			if not o.Parent or v.Magnitude < 1 then continue end
			track(o, now)
			local into = v:Dot(m.n)
			if into < 6 then continue end
			local d = -(o.Position - m.c):Dot(m.n)
			if d < -1 or d > 110 then continue end
			local eta = d / into
			if eta > 1.7 or (be and eta >= be) or not isb(o) or owner(o) == lp then continue end
			hit, be = o, eta
		end
		return hit
	end

	local function effort(r0, gap)
		local bsh, bw, bi = 6, 0
		local spec = st.spec
		for i = 1, sm.n do
			local te = pt[i]
			if te > spec.dur then continue end
			local fx, fz = px[i] - r0.X, pz[i] - r0.Z
			if math.abs(fx * st.lx + fz * st.lz) > k.depth + 1 then continue end
			local need = math.max(math.abs(fx * st.rx + fz * st.rz) - k.mid, 0)
			local short = math.max(need - spec.speed * (te - spec.lag + k.slide), 0)
			if short < bsh then bi, bsh, bw = i, short, te - spec.lag - need / spec.speed end
		end
		if not bi or bsh <= 0 and bw > gap then return end
		local left = (px[bi] - r0.X) * st.rx + (pz[bi] - r0.Z) * st.rz < 0
		local _, hi = low(pt[bi])
		local lowb = py[bi] - r0.Y <= hi
		go(left and (lowb and "GK Z" or "GK Z2") or (lowb and "GK C" or "GK C2"), false, 0, left and "left" or "right")
	end

	function gk.dive(now)
		local gap = math.clamp(now - last, 1 / 240, 0.05)
		last = now
		if now < busy or held() or hum.Health <= 0 then return end
		local m = gl.own(hrp.Position)
		if not m then return end
		local b = threat(m, now)
		if not b or not keeper() then return end
		local t = tm()
		if not t or t.GetUsing() or not frame() then return end
		local s, floor = trk[b], m.floor + 1.25
		sim(b, s, now, floor, m, 110)
		if not sm.on or fl.unsure or fl.guess and not line(b, m) then return end
		local alt = not fl.bv and fl.hold > 0 and fl.ay > 0
		if alt then sim(b, s, now, floor, m, 110, sm.n) end
		local r0 = hrp.Position
		local top, first = -math.huge
		bs.btn = nil
		for i = 1, sm.n do
			local te = pt[i]
			local fx, fz = px[i] - r0.X, pz[i] - r0.Z
			local h = py[i] - r0.Y
			st.h2 = alt and qy[i] - r0.Y or h
			opts(te, fx * st.rx + fz * st.rz, fx * st.lx + fz * st.lz, h)
			if pk.btn then
				first = first or te
				local score = pk.score - 0.5 * (te - first)
				if score > top then
					top = score
					bs.btn, bs.n, bs.jump, bs.tau, bs.axis, bs.te, bs.i = pk.btn, pk.n, pk.jump, pk.tau, pk.axis, te, i
				end
			end
		end
		if not bs.btn then return effort(r0, gap) end
		if bs.te - bs.n > gap or cut(b, bs.i) then return end
		go(bs.btn, bs.jump, bs.tau, bs.axis)
	end

	-- auto catch
	local function posed()
		local torso = chr and chr:FindFirstChild("Torso")
		if not torso then return false end
		for _, w in torso:GetChildren() do
			if w:IsA("Weld") and w.Part1 and string.find(w.Part1.Name, "Arm", 1, true) then return true end
		end
		return false
	end

	local function grab(b, t0)
		repeat rs.Heartbeat:Wait() until posed() or os.clock() - t0 > 0.12
		while os.clock() - t0 < 0.55 and posed() and not held() and b.Parent and hrp do
			if (b.Position - hrp.Position).Magnitude <= md.g.cr then
				for _, p in lmb do
					firetouchinterest(p, b, 0)
					firetouchinterest(p, b, 1)
				end
			end
			rs.Heartbeat:Wait()
		end
		cbusy = false
	end

	function gk.catch(now, b)
		if cbusy or not (b and md.g.cr) or now < free or now < busy or held() then return end
		local off, v = b.Position - hrp.Position, b.AssemblyLinearVelocity
		local d = off.Magnitude
		if d > md.g.cr or v:Dot(off) > 4 * d or owner(b) == lp and v.Magnitude > 2 or not keeper() then return end
		local t = tm()
		if not t or t.GetUsing() or lp:FindFirstChild("handsOnCooldown") then return end
		cbusy = true
		rch.lend(b, now + 0.6, md.g.cr)
		press(off.Y >= 0 and "High Catch" or "Low Catch")
		task.spawn(grab, b, now)
	end

	function gk.settle()
		local t = tm()
		local b = t and t.getHeldBall()
		if not b then return end
		local dl = os.clock() + 0.6
		task.spawn(function()
			repeat
				for _, c in b:GetChildren() do
					if mvs[c.ClassName] or c.Name == "Curve" then c:Destroy() end
				end
				if hrp and hum then
					local v = hrp.AssemblyLinearVelocity
					if (v * flat).Magnitude > hum.WalkSpeed + 10 then
						t.DestroyBodyMovers()
						hrp.AssemblyLinearVelocity = Vector3.new(0, math.min(v.Y, 0), 0)
					end
				end
				rs.Heartbeat:Wait()
			until os.clock() > dl or not b.Parent
		end)
	end

	function gk.free() free = os.clock() + 1.2 end

	function gk.path(b, now, floor, m, n)
		sim(b, track(b, now), now, floor, m, n)
		return sm.n, sm.on, pt, px, py, pz
	end

	gk.stop = camon
end

-- auto leg
local leg = {}
do
	local fn, slot

	local function using(t)
		if fn ~= t.SetUsing then
			fn, slot = t.SetUsing, nil
			for i, v in debug.getupvalues(fn) do
				if type(v) == "boolean" then slot = i end
			end
		end
		if slot then return debug.getupvalue(fn, slot) end
		return t.GetUsing()
	end

	function leg.step(b)
		local t = tm()
		if not (t and b) or using(t) then return end
		local d = (b.Position - hrp.Position):Dot(hrp.CFrame.RightVector)
		local f = d > 0 and "R" or "L"
		if math.abs(d) < 0.1 or t.check() == f then return end
		t.Set(f)
		local st, il = start()
		local a, c = st and st:FindFirstChild("Foot"), il and il:FindFirstChild("Foot")
		if a then a.Text = f end
		if c then c.Text = f end
	end
end

-- platform spoofer
local plat = {}
do
	local uis = cloneref(game:GetService("UserInputService"))
	local cl, ids = rep:FindFirstChild("Client"), { pc = 1, mobile = 2, console = 3 }
	local real = uis.GamepadEnabled and 3 or uis.TouchEnabled and 2 or 1
	local con

	local function apply()
		local cur, want = lp:GetAttribute("Platform"), md.p.on and ids[md.p.v] or real
		if cl and cur ~= nil and cur ~= want then cl:FireServer("Platform", want) end
	end

	function plat.sync()
		if md.p.on and not con then
			con = lp:GetAttributeChangedSignal("Platform"):Connect(apply)
		elseif not md.p.on and con then
			con:Disconnect()
			con = nil
		end
		apply()
	end
end

-- shield
local shd = {}
do
	local cv, co, lit = rep:FindFirstChild("ChangeValue"), rep:FindFirstChild("ChangeOwner"), cloneref(game:GetService("Lighting"))
	local pb, po, took
	local kick, fire = 0, 0

	local function side(p)
		local n = p.Team and p.Team.Name or ""
		return string.find(n, "Home", 1, true) and 1 or string.find(n, "Away", 1, true) and 2, string.sub(n, 1, 1) == "-"
	end

	local function foe(p)
		if not p or p == lp then return false end
		local s, gk = side(p)
		return not gk and (not s or s ~= side(lp))
	end

	function shd.step(now, b)
		if b ~= pb then
			pb, po, took = b, b and owner(b), nil
			return
		end
		if not (b and cv and co and md.s.r) then return end
		local o, bv, d = owner(b), b:FindFirstChild(lp.Name), (b.Position - hrp.Position).Magnitude
		if bv and bv:IsA("BodyVelocity") and bv.Velocity.Magnitude >= 40 then kick = now end
		if took and o == lp then
			local push = b:FindFirstChild(took.Name)
			if push then push:Destroy() end
			b.AssemblyLinearVelocity = hrp.AssemblyLinearVelocity * flat + b.AssemblyLinearVelocity * up
			took = nil
		elseif took and now - fire > 0.6 then
			took = nil
		end
		if po == lp and foe(o) and d <= md.s.r and now - kick > 0.5 and now - fire > 0.15 and not held() and not lit:FindFirstChild("Goal") then
			fire, took = now, o
			cv:FireServer(b)
			co:FireServer(b)
		end
		po = o
	end
end

-- auto follow
local fol = {}
do
	local tag, bound, ctl = rnd(), false

	local function travel(s, t)
		local d = 0
		if s > 24 then
			local t1 = math.min(t, (s - 24) / 31)
			d, s, t = s * t1 - 15.5 * t1 * t1, s - 31 * t1, t - t1
		end
		local t2 = math.min(t, s / 12)
		return d + s * t2 - 6 * t2 * t2
	end

	local function walk()
		if not (hrp and hum and hrp.Parent) or hum.Health <= 0 or held() then return end
		ctl = ctl or require(lp.PlayerScripts.PlayerModule):GetControls()
		if ctl:GetMoveVector().Magnitude > 0 then return end
		local b = near()
		if not b then return end
		local me, p, v = hrp.Position, b.Position, b.AssemblyLinearVelocity * flat
		local s, q = v.Magnitude, p
		if s > 1 then
			local dir, air = v / s, p.Y > me.Y
			for t = 0.05, 1.5, 0.05 do
				q = p + dir * (air and s * t or travel(s, t))
				if ((q - me) * flat).Magnitude <= hum.WalkSpeed * t then break end
			end
		end
		local d = (q - me) * flat
		if d.Magnitude > 0.5 then hum:Move(d.Unit, false) end
	end

	function fol.sync()
		if md.f.on and not bound then
			bound = true
			rs:BindToRenderStep(tag, Enum.RenderPriority.Input.Value + 1, walk)
		elseif not md.f.on and bound then
			bound = false
			rs:UnbindFromRenderStep(tag)
		end
	end
end

-- avatar stealer
local ava = {}
do
	local kinds = { Shirt = true, Pants = true, ShirtGraphic = true, BodyColors = true, CharacterMesh = true, Accessory = true }
	local mine, worn, looks = {}, {}, {}
	local cur, face, old, watch
	local tok = 0

	local function strip(o)
		if not kinds[o.ClassName] or worn[o] then return end
		mine[o] = o.Parent
		o.Parent = nil
	end

	local function undo()
		if watch then
			watch:Disconnect()
			watch = nil
		end
		for o in worn do o:Destroy() end
		for o, p in mine do
			if p.Parent then o.Parent = p end
		end
		if face and face.Parent then face.Texture = old end
		table.clear(worn)
		table.clear(mine)
		face = nil
	end

	local function uid(n)
		local q = string.lower(n)
		for _, p in plrs:GetPlayers() do
			if string.sub(string.lower(p.Name), 1, #q) == q or string.sub(string.lower(p.DisplayName), 1, #q) == q then return p.UserId end
		end
		return plrs:GetUserIdFromNameAsync(n)
	end

	local function hat(x, c)
		local h = x:FindFirstChild("Handle")
		if not h then return end
		h.CanCollide, h.CanTouch, h.CanQuery, h.Massless = false, false, false, true
		local a = h:FindFirstChildOfClass("Attachment")
		local to = a and c:FindFirstChild(a.Name, true)
		local w = Instance.new("Weld")
		w.Name, w.Part0, w.Part1 = rnd(), h, to and to.Parent or c.Head
		w.C0, w.C1 = to and a.CFrame or x.AttachmentPoint, to and to.CFrame or CFrame.new(0, 0.5, 0)
		w.Parent = h
		x.Parent = c
	end

	local function dress(c, m)
		for _, o in c:GetChildren() do strip(o) end
		watch = c.ChildAdded:Connect(strip)
		for _, o in m:GetChildren() do
			if kinds[o.ClassName] then
				local x = o:Clone()
				worn[x] = true
				if x:IsA("Accessory") then hat(x, c) else x.Parent = c end
			end
		end
		local f, head = m:FindFirstChild("face"), c:FindFirstChild("Head")
		face = f and f:IsA("Decal") and head and head:FindFirstChild("face")
		if face then face.Texture, old = f.Texture, face.Texture end
	end

	local function wear(n, my)
		local id = uid(n)
		looks[id] = looks[id] or plrs:GetCharacterAppearanceAsync(id)
		if my == tok and chr and hum then dress(chr, looks[id]) end
	end

	function ava.sync()
		local want = md.a.on and md.a.n ~= "" and md.a.n or nil
		if want == cur then return end
		cur, tok = want, tok + 1
		undo()
		if want then task.spawn(xpcall, wear, oops, want, tok) end
	end

	function ava.bind()
		undo()
		cur = nil
		ava.sync()
	end
end

-- ball predict
local prd = {}
do
	local rp, tris, hex, pts = RaycastParams.new(), {}, {}, {}
	local bulkp, bulkc, sig, rim = {}, {}, { n = -1 }, {}
	local at, last = 0, 1
	local fold, con
	local lv, spot, shown
	rp.FilterType, rp.RespectCanCollide = Enum.RaycastFilterType.Exclude, true
	for q = 1, 6 do rim[q] = Vector3.new(math.cos(q * math.pi / 3), 0, math.sin(q * math.pi / 3)) end

	local function piece(pool, i)
		local p = pool[i]
		if p then return p end
		p = Instance.new("Part")
		p.Name, p.Material, p.Transparency = rnd(), Enum.Material.Neon, 1
		p.Anchored, p.CanCollide, p.CanTouch, p.CanQuery, p.CastShadow = true, false, false, false, false
		p.Parent = fold
		pool[i], sig.dirty = p, true
		return p
	end

	local function put(p, a, b) bulkp[#bulkp + 1], bulkc[#bulkc + 1] = p, CFrame.lookAt((a + b) / 2, b) end

	local function hide()
		if not shown then return end
		shown, spot, sig.n = false, nil, -1
		for _, p in tris do p.Transparency = 1 end
		for _, p in hex do p.Transparency = 1 end
	end

	local function trace(b, now)
		rp.FilterDescendantsInstances = { fold, b, ws:FindFirstChild("WorkspaceCharacters"), chr }
		local hit = ws:Raycast(b.Position, Vector3.new(0, -60, 0), rp)
		local floor = (hit and hit.Position.Y or b.Position.Y - 1.25) + 1.25
		local n, _, _, px, py, pz = gk.path(b, now, floor, nil, 150)
		local c = 1
		pts[1] = b.Position
		for i = 2, n, 2 do
			local p = Vector3.new(px[i], py[i], pz[i])
			local w = ws:Raycast(pts[c], p - pts[c], rp)
			c += 1
			pts[c] = w and w.Normal.Y < 0.6 and w.Position or p
			if pts[c] ~= p or py[i] <= floor + 0.05 and py[i - 1] > floor + 0.05 then break end
		end
		for i = c + 1, #pts do pts[i] = nil end
		return c
	end

	local function tri(n, p, dir, side, r, sz, col, tr, set)
		local a, b, c = p + dir * r, p + (side * 0.866 - dir * 0.5) * r, p - (side * 0.866 + dir * 0.5) * r
		local e1, e2, e3 = piece(tris, n * 3 - 2), piece(tris, n * 3 - 1), piece(tris, n * 3)
		if set then
			e1.Size, e2.Size, e3.Size = sz, sz, sz
			e1.Color, e2.Color, e3.Color = col, col, col
			e1.Transparency, e2.Transparency, e3.Transparency = tr, tr, tr
		end
		put(e1, a, b)
		put(e2, b, c)
		put(e3, c, a)
	end

	local function ground(spin, r, col, set)
		local sz = Vector3.new(0.12, 0.06, r)
		for q = 1, 6 do
			local p = piece(hex, q)
			p.Size = sz
			if set then p.Color, p.Transparency = col, 0.1 end
			put(p, spin * (rim[q] * r), spin * (rim[q % 6 + 1] * r))
		end
	end

	local function draw(first, land)
		shown = true
		local eye, col = ws.CurrentCamera.CFrame.Position, md.v.c
		local total = 0
		for i = first + 1, land do total += (pts[i] - pts[i - 1]).Magnitude end
		local gap = math.max(2.6, total / 24)
		local size = math.floor(math.min(gap / 2.6, 2.5) * 20 + 0.5) / 20
		local w = 0.13 * math.min(size, 1.8)
		local fresh = sig.dirty or sig.n < 0 or sig.size ~= size or sig.col ~= col
		table.clear(bulkp)
		table.clear(bulkc)
		local n, acc, want = 0, 0, gap - (os.clock() * 7 * size) % gap
		for i = first + 1, land do
			local seg = pts[i] - pts[i - 1]
			local len = seg.Magnitude
			while len > 0 and acc + len >= want and n < 24 do
				n += 1
				local p, dir = pts[i - 1] + seg * ((want - acc) / len), seg.Unit
				local side, k = dir:Cross(eye - p), n / 24
				local r = 0.43 * size * (1 - 0.45 * k)
				side = side.Magnitude > 1e-3 and side.Unit or up
				tri(n, p, dir, side, r, Vector3.new(w, w, r * 1.732), col, 0.05 + 0.65 * k, fresh or n > sig.n)
				want += gap
			end
			acc += len
		end
		if fresh or n < sig.n then for i = n * 3 + 1, #tris do tris[i].Transparency = 1 end end
		local g = pts[land] - Vector3.new(0, 1.2, 0)
		spot = spot and spot:Lerp(g, 0.35) or g
		ground(CFrame.new(spot) * CFrame.Angles(0, os.clock() * 0.6, 0), 1.86 + math.sin(os.clock() * 5) * 0.14, col, fresh)
		ws:BulkMoveTo(bulkp, bulkc, Enum.BulkMoveMode.FireCFrameChanged)
		sig.size, sig.col, sig.n, sig.dirty = size, col, n, false
	end

	local function frame()
		local b, now = near(), os.clock()
		local v = b and b.AssemblyLinearVelocity
		if not v or v.Magnitude < 3 or held() then return hide() end
		if now - at >= 0.1 or (v - lv).Magnitude > 8 then at, lv, last = now, v, trace(b, now) end
		local first = math.max(1, math.min(1 + math.floor((now - at) * 30), last - 1))
		pts[first] = b.Position
		draw(first, last)
	end

	function prd.sync()
		if md.v.on and not con then
			fold = Instance.new("Folder")
			fold.Name, fold.Parent = rnd(), ws.CurrentCamera
			con = rs.PreRender:Connect(function() xpcall(frame, oops) end)
		elseif not md.v.on and con then
			con:Disconnect()
			fold:Destroy()
			con, fold, shown = nil, nil, false
			table.clear(tris)
			table.clear(hex)
		end
	end
end

do
	local hb

	local function step()
		if not (hrp and hum and hrp.Parent) then return end
		local now, b = os.clock(), near()
		if md.g.dive then gk.dive(now) end
		if md.g.catch then gk.catch(now, b) end
		if md.l.on then leg.step(b) end
		if md.s.on then shd.step(now, b) end
		rch.step(now, b)
	end

	sync = function()
		local on = md.r.on or md.b.on or md.g.dive or md.g.catch or md.l.on or md.s.on
		rch.sync()
		prd.sync()
		plat.sync()
		fol.sync()
		ava.sync()
		if on and not hb then
			hb = rs.Heartbeat:Connect(function() xpcall(step, oops) end)
		elseif not on and hb then
			hb:Disconnect()
			hb = nil
			rch.stop()
		end
	end
end

do
	local lnm = { "Head", "Torso", "Right Arm", "Left Arm", "Right Leg", "Left Leg" }

	local function bind(c)
		c = c or lp.Character
		if not c then return end
		chr, hrp, hum = c, nil, nil
		table.clear(lmb)
		for _, x in arm do x:Disconnect() end
		table.clear(arm)
		rch.bind()
		local h, r = c:WaitForChild("Humanoid"), c:WaitForChild("HumanoidRootPart")
		for _, n in lnm do
			local p = c:WaitForChild(n, 5)
			if p then lmb[#lmb + 1] = p end
		end
		if chr ~= c then return end
		hum, hrp = h, r
		rch.bind()
		ava.bind()
		local ra = c:FindFirstChild("Right Arm")
		if not ra then return end
		arm[1] = ra.ChildAdded:Connect(function(o) if o.Name == "handsOn" and (md.g.dive or md.g.catch) then gk.settle() end end)
		arm[2] = ra.ChildRemoved:Connect(function(o) if o.Name == "handsOn" then gk.free() end end)
	end

	startb = function()
		if lp.Character then task.spawn(bind, lp.Character) end
		cons[#cons + 1] = lp.CharacterAdded:Connect(bind)
	end
end

local M = {}
local started = false

function M.Stop()
	if not started then return end
	started = false
	for _, m in md do if m.on then m.on = false end end
	md.g.dive, md.g.catch = false, false
	sync()
	gk.stop()
	for _, c in cons do c:Disconnect() end
	for _, c in arm do c:Disconnect() end
	table.clear(cons)
	table.clear(arm)
	table.clear(bls)
end

function M.Build(win)
	if started then M.Stop() end
	started = true
	startw()
	startb()
	local tgl = {}
	do
		local cf, sq = { Save = function() end, Load = function() end }, false
		pcall(function() cf = win.ConfigManager:CreateConfig("nexusvip") end)
		local mn, au = win:Section({ Title = "Principal", Opened = true }), win:Section({ Title = "Automatico", Opened = true })
		local ms = win:Section({ Title = "Extras", Opened = true })

		local function save()
			if sq then return end
			sq = true
			task.delay(1, function()
				sq = false
				cf:Save()
			end)
		end

		local function set(m, key)
			return function(v)
				m[key] = v
				sync()
				save()
			end
		end

		local function lim(m, key, lo, hi)
			return function(v)
				local n = tonumber(v)
				if not n then return end
				m[key] = math.clamp(n, lo, hi)
				save()
			end
		end

		local function tab(name, icon, k, other)
			local m = md[k]

			local function flip(v)
				m.on = v
				if v and md[other].on and tgl[other] then tgl[other]:Set(false) end
				sync()
				save()
			end

			local t = mn:Tab({ Title = name })
			tgl[k] = t:Toggle({ Title = name, Flag = "vz_" .. k .. "on", Value = m.on, Callback = flip })
			m.sz = m.sz or 3
			t:Slider({ Title = "Tamanho do alcance", Flag = "vz_" .. k .. "sz", Value = { Min = 0.5, Max = 20, Default = m.sz }, Step = 0.5, Callback = lim(m, "sz", 0.5, 20) })
			t:Divider()
			t:Toggle({ Title = "Visualizador", Flag = "vz_" .. k .. "vis", Value = m.vis, Callback = set(m, "vis") })
			t:Colorpicker({ Title = "Cor do visualizador", Flag = "vz_" .. k .. "c", Default = m.c, Callback = set(m, "c") })
			t:Slider({ Title = "Transparencia do visualizador", Flag = "vz_" .. k .. "a", Value = { Min = 0, Max = 1, Default = m.a }, Step = 0.05, Callback = set(m, "a") })
		end

		md.r.on = false
		tab("Reach da Bola (VIP)", "lucide:circle-dot", "b", "r")

		local t = mn:Tab({ Title = "Escudo" })
		t:Toggle({ Title = "Escudo", Flag = "vz_son", Value = md.s.on, Callback = set(md.s, "on") })
		md.s.r = md.s.r or 6
		t:Slider({ Title = "Alcance do escudo", Flag = "vz_sr", Value = { Min = 2, Max = 12, Default = md.s.r }, Step = 0.5, Callback = lim(md.s, "r", 2, 12) })

		t = mn:Tab({ Title = "Previsao da Bola" })
		t:Toggle({ Title = "Previsao da Bola", Flag = "vz_von", Value = md.v.on, Callback = set(md.v, "on") })
		t:Colorpicker({ Title = "Cor da previsao", Flag = "vz_vc", Default = md.v.c, Callback = set(md.v, "c") })

		t = au:Tab({ Title = "GK" })
		tgl.catch = t:Toggle({ Title = "Auto Catch", Flag = "vz_gcatch", Value = md.g.catch, Callback = set(md.g, "catch") })
		md.g.cr = md.g.cr or 10
		t:Slider({ Title = "Alcance do Catch", Flag = "vz_gcr", Value = { Min = 3, Max = 45, Default = md.g.cr }, Step = 1, Callback = lim(md.g, "cr", 3, 45) })
		t:Divider()
		tgl.dive = t:Toggle({ Title = "Auto Dive", Flag = "vz_gdive", Value = md.g.dive, Callback = set(md.g, "dive") })

		t = au:Tab({ Title = "Auto Perna" })
		t:Toggle({ Title = "Auto Perna", Flag = "vz_lon", Value = md.l.on, Callback = set(md.l, "on") })

		t = au:Tab({ Title = "Auto Seguir" })
		t:Toggle({ Title = "Seguir a bola", Flag = "vz_fon", Value = md.f.on, Callback = set(md.f, "on") })

		t = ms:Tab({ Title = "Simular Plataforma" })
		t:Toggle({ Title = "Simular Plataforma", Flag = "vz_pon", Value = md.p.on, Callback = set(md.p, "on") })
		t:Dropdown({ Title = "Plataforma", Flag = "vz_pv", Values = { "pc", "mobile", "console" }, Value = md.p.v, Callback = set(md.p, "v") })

		t = ms:Tab({ Title = "Copiar Avatar" })
		t:Toggle({ Title = "Copiar Avatar", Flag = "vz_aon", Value = md.a.on, Callback = set(md.a, "on") })
		t:Input({ Title = "Nome de usuario", Flag = "vz_an", Value = "", Placeholder = "", Callback = set(md.a, "n") })

		cf:Load()
	end
	M.Toggle = function(k)
		local t = tgl[k]
		if t and t.Set then pcall(function() t:Set(not md.g[k]) end) end
	end
	pcall(function() win:OnDestroy(function() M.Stop() end) end)
end

return M
end)()

local MiniGui, MiniConns = nil, {}
local function DestroyMini()
	for _, c in ipairs(MiniConns) do pcall(function() c:Disconnect() end) end
	table.clear(MiniConns)
	if MiniGui then pcall(function() MiniGui:Destroy() end) MiniGui = nil end
end

local MainWindow = nil
local TimerThread = nil
local TimerStop = false
local Expiring = false
local HotkeyConn = nil

_G.NexusLoadHub = function()
	SetLoadingTarget(25)
	TimerStop = false
	Expiring = false
	if HotkeyConn then HotkeyConn:Disconnect() HotkeyConn = nil end
	local HotkeysOn = true
	local ExpireKey
	RemoveBlur()
	FreshWindUI("Nexus")
	task.wait(0.4)
	SetLoadingTarget(45)

	MainWindow = WindUI:CreateWindow({
		Title = "NEXUS HUB",
		Author = "Angel e PH",
		Folder = "NexusHub",
		Size = FitSize(520, 360),
		Transparent = true,
		Theme = "Dark",
		SideBarWidth = IS_MOBILE and 130 or 140,
		HasOutline = false,
		Resizable = true,
	})

	AddTag(MainWindow, { Title = "NEXUS HUB", Color = Color3.fromHex("#d9d9d9"), Radius = 6 })
	AddTag(MainWindow, { Title = "discord.gg/BkwDjRB4w", Color = Color3.fromHex("#999999"), Radius = 6 })

	PolishWindow(MainWindow)
	SetLoadingTarget(60)

	local StatusTab = AddTab(MainWindow, { Title = "Status", Border = true })

	AddSection(StatusTab, { Title = "Controles Rapidos" })

	local Toggles = {}
	local MiniUpdate = function() end
	local MiniSetVisible = function() end
	local function Refresh()
		if Cfg.AutoDive or Cfg.AutoCatch or Cfg.AutoPosition or Cfg.Predict or Cfg.ReachOn or Cfg.ReachActive then Start() else Stop() end
	end
	local function PushToggle(key, v)
		local t = Toggles[key]
		if type(t) == "table" and type(t.Set) == "function" then pcall(function() t:Set(v) end) end
	end
	local function SetAutoDive(v)
		v = v and true or false
		if Cfg.AutoDive == v then return end
		Cfg.AutoDive = v
		Refresh()
		PushToggle("Dive", v)
		MiniUpdate()
		Notify({ Title = "Defesa Automatica", Content = v and "ATIVADA" or "DESATIVADA", Duration = 2, Icon = v and "check" or "x" })
	end
	local function SetAutoCatch(v)
		v = v and true or false
		if Cfg.AutoCatch == v then return end
		Cfg.AutoCatch = v
		Refresh()
		PushToggle("Catch", v)
		MiniUpdate()
		Notify({ Title = "Defesa de Bola", Content = v and "ATIVADA" or "DESATIVADA", Duration = 2, Icon = v and "check" or "x" })
	end
	local function SetAutoPosition(v)
		v = v and true or false
		if Cfg.AutoPosition == v then return end
		Cfg.AutoPosition = v
		if not v and Humanoid then pcall(function() Humanoid:Move(Vector3.zero, false) end) end
		Refresh()
		Notify({ Title = "Auto Posicionamento", Content = v and "ATIVADO" or "DESATIVADO", Duration = 2, Icon = v and "check" or "x" })
	end
	local function SetPredict(v)
		v = v and true or false
		if Cfg.Predict == v then return end
		SetCfg("Predict", v)
		if not v then ClearPredict() end
		Refresh()
		PushToggle("Predict", v)
		Notify({ Title = "Trajetoria", Content = v and "ATIVADA" or "DESATIVADA", Duration = 2, Icon = v and "check" or "x" })
	end

	local function SetLag(v)
		v = v and true or false
		if Cfg.LagOn == v then return end
		Cfg.LagOn = v
		_G.NexusLag = v or nil
		if v then
			LAG.Run(Cfg.LagLevel)
		else
			LAG.HideScreen()
			LAG.Restore()
			Notify({ Title = "Otimizador de Lag", Content = "DESATIVADO (visual restaurado)", Duration = 3 })
		end
	end

	local REACH_VALUES = {}
	for i = 7, 20 do REACH_VALUES[#REACH_VALUES + 1] = string.format("%.1f", i / 2) end
	local ReachDropdown
	local function SetReach(v)
		v = v and true or false
		if Cfg.ReachOn == v then return end
		Cfg.ReachOn = v
		ReachSphereUpdate()
		Refresh()
		PushToggle("Reach", v)
		MiniUpdate()
		Notify({ Title = "Reach", Content = v and ("ATIVADO - " .. string.format("%.1f", Cfg.ReachDist)) or "DESATIVADO", Duration = 2, Icon = v and "check" or "x" })
	end
	local function SetReachDist(v)
		v = math.clamp(math.floor((tonumber(v) or 5) * 2 + 0.5) / 2, 3.5, 10)
		if Cfg.ReachDist == v then return end
		SetCfg("ReachDist", v)
		ReachSphereUpdate()
		MiniUpdate()
		if ReachDropdown then
			local label = string.format("%.1f", v)
			pcall(function() ReachDropdown:Select(label) end)
		end
	end

	Toggles.Position = AddToggle(StatusTab, {
		Title = "Auto Posicionamento",
		Desc = "Move o goleiro em direcao ao ponto previsto da bola, limitado a 12 studs por ajuste.",
		Value = Cfg.AutoPosition,
		Callback = function(v) SetAutoPosition(v) end,
	})
	Refresh()

	-- ===== BOTAO FLUTUANTE NEXUS HUB =====
	do
		DestroyMini()
		local isOpen = true
		local gui = Instance.new("ScreenGui")
		gui.Name = "NexusMini"
		gui.ResetOnSpawn = false
		gui.IgnoreGuiInset = true
		gui.DisplayOrder = 827
		gui.ZIndexBehavior = Enum.ZIndexBehavior.Global
		local okParent = pcall(function() gui.Parent = (gethui and gethui()) or CoreGui end)
		if not okParent or not gui.Parent then gui.Parent = PlayerGui end
		MiniGui = gui

		local pill = Instance.new("Frame")
		pill.Size = UDim2.fromOffset(190, 56)
		pill.Position = UDim2.new(0, 20, 0.5, -28)
		pill.BackgroundColor3 = Color3.fromRGB(50, 50, 50)
		pill.BorderSizePixel = 0
		pill.Parent = gui
		local pc = Instance.new("UICorner") pc.CornerRadius = UDim.new(0, 28) pc.Parent = pill

		local line = Instance.new("Frame")
		line.Size = UDim2.new(0.7, 0, 0, 3)
		line.Position = UDim2.new(0.15, 0, 1, -8)
		line.BackgroundColor3 = Color3.fromRGB(255, 210, 0)
		line.BorderSizePixel = 0
		line.Parent = pill
		local lc = Instance.new("UICorner") lc.CornerRadius = UDim.new(1, 0) lc.Parent = line

		local title = Instance.new("TextLabel")
		title.Size = UDim2.new(0, 120, 1, -8)
		title.Position = UDim2.fromOffset(14, 0)
		title.BackgroundTransparency = 1
		title.Text = "NEXUS HUB"
		title.TextColor3 = Color3.fromRGB(255, 255, 255)
		title.TextSize = 16
		title.Font = Enum.Font.GothamBold
		title.TextXAlignment = Enum.TextXAlignment.Left
		title.Parent = pill

		local div = Instance.new("Frame")
		div.Size = UDim2.new(0, 1, 0.5, 0)
		div.Position = UDim2.new(0, 134, 0.25, -2)
		div.BackgroundColor3 = Color3.fromRGB(100, 100, 100)
		div.BorderSizePixel = 0
		div.Parent = pill

		local act = Instance.new("TextLabel")
		act.Size = UDim2.new(0, 54, 1, -8)
		act.Position = UDim2.new(1, -56, 0, 0)
		act.BackgroundTransparency = 1
		act.TextSize = 13
		act.Font = Enum.Font.GothamBold
		act.Parent = pill

		local function paint()
			act.Text = isOpen and "Fechar" or "Abrir"
			act.TextColor3 = isOpen and Color3.fromRGB(190, 190, 190) or Color3.fromRGB(255, 210, 0)
			pill.BackgroundColor3 = isOpen and Color3.fromRGB(50, 50, 50) or Color3.fromRGB(32, 32, 32)
		end

		-- abre/fecha o menu (liga/desliga a tela do WindUI; o botao em si fica sempre visivel)
		local function SetHubOpen(open)
			isOpen = open and true or false
			for _, parent in ipairs(GetGuiParents()) do
				pcall(function()
					for _, g in ipairs(parent:GetChildren()) do
						if IsWindUiGui(g) then g.Enabled = isOpen end
					end
				end)
			end
			paint()
		end
		local function ToggleHub() SetHubOpen(not isOpen) end
		paint()

		-- tecla K
		table.insert(MiniConns, UserInputService.InputBegan:Connect(function(input, gp)
			if gp or not Alive() then return end
			if input.KeyCode == Enum.KeyCode.K then ToggleHub() end
		end))

		-- clicar no botao (em qualquer lugar) abre/fecha; arrastar move
		local dragging, moved, dragStart, startPos = false, false, nil, nil
		table.insert(MiniConns, pill.InputBegan:Connect(function(input)
			if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
				dragging, moved = true, false
				dragStart = input.Position
				startPos = pill.Position
			end
		end))
		table.insert(MiniConns, UserInputService.InputChanged:Connect(function(input)
			if not dragging then return end
			if input.UserInputType == Enum.UserInputType.MouseMovement or input.UserInputType == Enum.UserInputType.Touch then
				local d = input.Position - dragStart
				if not moved and d.Magnitude < 6 then return end
				moved = true
				local v = GetViewport()
				local x = math.clamp(startPos.X.Offset + d.X, 0, math.max(0, v.X - pill.AbsoluteSize.X))
				local y = math.clamp(startPos.Y.Offset + d.Y, 0, math.max(0, v.Y - pill.AbsoluteSize.Y))
				pill.Position = UDim2.fromOffset(x, y)
			end
		end))
		table.insert(MiniConns, UserInputService.InputEnded:Connect(function(input)
			if not dragging then return end
			if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
				dragging = false
				if not moved then ToggleHub() end
			end
		end))
	end

	HotkeyConn = UserInputService.InputBegan:Connect(function(input, gp)
		if gp or not Alive() or not HotkeysOn then return end
		if input.KeyCode == Enum.KeyCode.F then
			pcall(function() _G.NexusVIP.Toggle("dive") end)
		elseif input.KeyCode == Enum.KeyCode.G then
			pcall(function() _G.NexusVIP.Toggle("catch") end)
		end
	end)

	AddSection(StatusTab, { Title = "Estado do Hub" })

	local StatusParagraph = AddParagraph(StatusTab, {
		Title = "Sistema",
		Desc = "Key: Carregando...",
	})

	local BallStatusLabel = AddParagraph(StatusTab, {
		Title = "Bola",
		Desc = "Nenhuma bola detectada.",
	})

	AddButton(StatusTab, {
		Title = "Atualizar Status",
		Desc = "Forca atualizacao das informacoes",
		Callback = function()
			local ball = GetBall()
			local ballTxt = ball and ("Detectada a " .. math.floor((ball.Position - (Root and Root.Position or Vector3.zero)).Magnitude) .. " studs") or "Nenhuma bola detectada."
			SetParagraph(BallStatusLabel, "Bola", ballTxt)
			Notify({ Title = "Status", Content = "Atualizado!", Duration = 2 })
		end,
	})

	AddSection(StatusTab, { Title = "Atalhos" })

	AddParagraph(StatusTab, {
		Title = "Teclas",
		Desc = "K - Abre/Fecha o Hub (PC)\nBotao NEXUS HUB (cinza) - Abre/Fecha\nF - Auto Dive\nG - Auto Catch\n\nUse as abas a esquerda pra navegar.",
	})

	AddButton(StatusTab, {
		Title = "Resetar Key",
		Desc = "Apaga sua key salva e forca digitar de novo.",
		Callback = function()
			ClearSavedKey()
			Notify({ Title = "Key", Content = "Key apagada! Voltando para a tela de key...", Duration = 3 })
			task.delay(1.2, function() if ExpireKey then ExpireKey() end end)
		end,
	})

	SetLoadingTarget(72)

	local FieldTab = AddTab(MainWindow, { Title = "Campo", Border = true })

	AddSection(FieldTab, { Title = "Cor do Gramado" })
	AddDropdown(FieldTab, {
		Title = "Escolher Cor do Campo",
		Desc = "Altera apenas a cor do gramado/campo de futebol.",
		Multi = false,
		Value = "Verde",
		Values = { "Preto", "Azul", "Ciano", "Verde", "Verde Escuro" },
		Callback = function(v)
			local selectedColor = FieldColors[v]
			if selectedColor then
				SetFieldColor(selectedColor)
				Notify({ Title = "Campo", Content = "Cor do campo alterada para " .. v .. "!", Duration = 3 })
			end
		end,
	})
	AddButton(FieldTab, {
		Title = "Restaurar Cor Original",
		Desc = "Volta a cor padrao do campo.",
		Callback = function()
			RestoreFieldColor()
			Notify({ Title = "Campo", Content = "Cor original do campo restaurada!", Duration = 3 })
		end,
	})

	local SkyTab = AddTab(MainWindow, { Title = "Sky", Border = true })

	AddSection(SkyTab, { Title = "Skies Disponiveis" })
	AddButton(SkyTab, { Title = "Green Sky",     Icon = "lucide:cloud", Callback = function() ForceSky("113859918879279") Notify({ Title = "Sky", Content = "Green Sky aplicado",     Duration = 3 }) end })
	AddButton(SkyTab, { Title = "Pink Sky",      Icon = "lucide:cloud", Callback = function() ForceSky("96902346573845")  Notify({ Title = "Sky", Content = "Pink Sky aplicado",      Duration = 3 }) end })
	AddButton(SkyTab, { Title = "Minecraft Sky", Callback = function() ForceSky("96736589365838")  Notify({ Title = "Sky", Content = "Minecraft Sky aplicado", Duration = 3 }) end })

	AddSection(SkyTab, { Title = "Restaurar" })
	AddButton(SkyTab, {
		Title = "Restaurar Sky Original",
		Desc = "Volta o ceu original do jogo.",
		Callback = function()
			RestaurarSky()
			Notify({ Title = "Sky", Content = "Sky restaurado", Duration = 3 })
		end,
	})
	SetLoadingTarget(84)

	SetLoadingTarget(92)

	local okVIP, errVIP = pcall(function() _G.NexusVIP.Build(MainWindow) end)
	if not okVIP then warn("NEXUS VIP erro: " .. tostring(errVIP)) end

	--===============================================================
	-- NEXUS AI CORE v2.0 - modulo aditivo, preserva o HUB original
	--===============================================================
	local NexusAI = {
		Running = true,
		Monitor = false,
		Connections = {},
		Events = {},
		LastScan = nil,
		LastScanAt = 0,
		Memory = {},
		IntentStats = {},
		LastAnalysis = nil,
		Command = "",
		MaxPerRoot = 700,
	}

	local function NAI_Log(kind, message)
		local entry = { Time = os.date("%H:%M:%S"), Kind = tostring(kind), Message = tostring(message) }
		table.insert(NexusAI.Events, 1, entry)
		while #NexusAI.Events > 30 do table.remove(NexusAI.Events) end
	end

	local function NAI_Normalize(value)
		local s = string.lower(tostring(value or ""))
		local map = {
			["á"]="a",["à"]="a",["ã"]="a",["â"]="a",["é"]="e",["ê"]="e",["í"]="i",["ó"]="o",["ô"]="o",["õ"]="o",["ú"]="u",["ç"]="c",
			["Á"]="a",["À"]="a",["Ã"]="a",["Â"]="a",["É"]="e",["Ê"]="e",["Í"]="i",["Ó"]="o",["Ô"]="o",["Õ"]="o",["Ú"]="u",["Ç"]="c",
		}
		for a,b in pairs(map) do s = s:gsub(a,b) end
		s = s:gsub("%s+", " "):gsub("^%s+", ""):gsub("%s+$", "")
		return s
	end

	local function NAI_HasAny(text, words)
		for _, word in ipairs(words) do if text:find(word, 1, true) then return true end end
		return false
	end

	local function NAI_Stop()
		NexusAI.Running = false
		NexusAI.Monitor = false
		for _, connection in ipairs(NexusAI.Connections) do pcall(function() connection:Disconnect() end) end
		table.clear(NexusAI.Connections)
	end
	_G.NexusAIStop = NAI_Stop

	local function NAI_GetPlayers()
		local list = {}
		local localCharacter = Player.Character
		local localRoot = localCharacter and localCharacter:FindFirstChild("HumanoidRootPart")
		for _, p in ipairs(Players:GetPlayers()) do
			local character = p.Character
			local root = character and character:FindFirstChild("HumanoidRootPart")
			local humanoid = character and character:FindFirstChildOfClass("Humanoid")
			local distance = root and localRoot and math.floor((root.Position - localRoot.Position).Magnitude) or nil
			local health = humanoid and math.floor(humanoid.Health) or nil
			table.insert(list, { Name = p.Name, Display = p.DisplayName, Distance = distance, Health = health })
		end
		return list
	end

	local function NAI_GetTools()
		local found, seen = {}, {}
		local containers = { Player:FindFirstChildOfClass("Backpack"), Player.Character }
		for _, container in ipairs(containers) do
			if container then
				for _, obj in ipairs(container:GetChildren()) do
					if obj:IsA("Tool") and not seen[obj] then
						seen[obj] = true
						table.insert(found, obj.Name)
					end
				end
			end
		end
		return found
	end

	local NAI_HAZARDS = { "tsunami", "tornado", "tornado", "earthquake", "quake", "volcano", "lava", "meteor", "meteoroid", "flood", "blizzard", "acid", "sandstorm", "thunder", "fire", "disaster", "hazard", "danger", "warning", "evacuate" }
	local NAI_TOOLS = { "gear", "tool", "sword", "medkit", "heal", "speed", "balloon", "coil", "grapple", "flashlight" }

	local function NAI_TripleScan()
		local roots = {
			{ Name = "Workspace", Object = Workspace },
			{ Name = "Lighting", Object = Lighting },
			{ Name = "PlayerGui", Object = PlayerGui },
			{ Name = "ReplicatedStorage", Object = ReplicatedStorage },
		}
		local report = { Objects = 0, Hazards = {}, ToolHints = {}, Roots = {}, Players = NAI_GetPlayers(), LocalTools = NAI_GetTools() }
		local seen = {}
		for _, rootInfo in ipairs(roots) do
			local ok, descendants = pcall(function() return rootInfo.Object:GetDescendants() end)
			local count = 0
			if ok and descendants then
				for _, obj in ipairs(descendants) do
					count += 1
					if count > NexusAI.MaxPerRoot then break end
					local name = NAI_Normalize(obj.Name)
					if not seen[obj] then
						seen[obj] = true
						report.Objects += 1
						if NAI_HasAny(name, NAI_HAZARDS) and #report.Hazards < 25 then
							table.insert(report.Hazards, rootInfo.Name .. ": " .. obj.Name .. " [" .. obj.ClassName .. "]")
						end
						if obj:IsA("Tool") or NAI_HasAny(name, NAI_TOOLS) then
							if #report.ToolHints < 20 then table.insert(report.ToolHints, rootInfo.Name .. ": " .. obj.Name) end
						end
					end
				end
			end
			table.insert(report.Roots, rootInfo.Name .. "=" .. tostring(count))
		end
		NexusAI.LastScan = report
		NexusAI.LastScanAt = os.clock()
		NAI_Log("SCAN", "Varredura tripla concluida: " .. report.Objects .. " objetos verificados.")
		return report
	end

	local function NAI_FormatList(items, limit, emptyText)
		if not items or #items == 0 then return emptyText end
		local out = {}
		for i = 1, math.min(#items, limit or 8) do out[#out + 1] = "- " .. tostring(items[i]) end
		if #items > (limit or 8) then out[#out + 1] = "... +" .. (#items - (limit or 8)) .. " outros" end
		return table.concat(out, "\n")
	end

	local AITab = AddTab(MainWindow, { Title = "NEXUS AI", Border = true })
	AddSection(AITab, { Title = "NEXUS CORE | Inteligencia local" })
	local AIStatus = AddParagraph(AITab, { Title = "Sistema", Desc = "CORE iniciado. Aguardando comando." })
	local AIOutput = AddParagraph(AITab, { Title = "Resposta", Desc = "Digite ajuda para ver os comandos." })
	local AIInputValue = ""

	local function NAI_Show(title, desc)
		SetParagraph(AIOutput, title, desc)
	end

	local function NAI_Status()
		local report = NexusAI.LastScan
		local scanText = report and (tostring(report.Objects) .. " objetos verificados") or "Ainda nao executada"
		local status = "CORE: " .. (NexusAI.Running and "ONLINE" or "OFFLINE") .. "\nMonitor: " .. (NexusAI.Monitor and "ATIVO" or "PARADO") .. "\nUltima varredura: " .. scanText .. "\nRegistros: " .. #NexusAI.Events
		NAI_Show("Status do NEXUS", status)
	end

	local function NAI_Scan()
		local report = NAI_TripleScan()
		local hazardText = NAI_FormatList(report.Hazards, 10, "Nenhum indicador de desastre encontrado pelos nomes dos objetos.")
		local toolText = NAI_FormatList(report.ToolHints, 8, "Nenhuma ferramenta/indicador encontrado.")
		local rootText = table.concat(report.Roots, " | ")
		NAI_Show("TRIPLE SCAN | Concluido", "Objetos verificados: " .. report.Objects .. "\n" .. rootText .. "\n\nPossiveis ameacas:\n" .. hazardText .. "\n\nFerramentas visiveis:\n" .. toolText .. "\n\nAviso: nomes sao apenas indicadores; confirme visualmente o evento.")
	end

	--===============================================================
	-- NEXUS BRAIN v2.0 - interpretacao, evidencias, permissao e memoria
	-- Motor heuristico local; nao se apresenta como modelo de IA remoto.
	--===============================================================
	NexusAI.Memory = NexusAI.Memory or {}
	NexusAI.IntentStats = NexusAI.IntentStats or {}
	NexusAI.LastAnalysis = nil
	NexusAI.LastScanAt = NexusAI.LastScanAt or 0

	local NAI_INTENT_RULES = {
		{ Name = "SERVER_GEAR", Terms = { "puxar gear", "dar gear", "spawn gear", "criar gear", "give gear", "conceder gear", "dar ferramenta" } },
		{ Name = "SERVER_ADMIN", Terms = { "destruir todos", "destrui todos", "matar todos", "matar geral", "kill all", "matar jogador", "banir jogador", "teleportar jogador", "controlar jogador", "iniciar tsunami", "spawn tsunami", "iniciar desastre", "forcar evento" } },
		{ Name = "EQUIP_LOCAL", Terms = { "equipar ", "equipa ", "colocar ferramenta", "usar ferramenta", "vestir ferramenta" } },
		{ Name = "MEMORY_CLEAR", Terms = { "limpar memoria", "apagar memoria", "esquecer historico de comandos" } },
		{ Name = "MONITOR_OFF", Terms = { "monitor off", "parar monitor", "desligar monitor", "parar spy", "parar vigilancia" } },
		{ Name = "MONITOR_ON", Terms = { "monitor on", "iniciar monitor", "ligar monitor", "vigiar", "iniciar vigilancia", "ativar spy" } },
		{ Name = "HELP", Terms = { "ajuda", "help", "comandos", "o que voce faz", "como funciona" } },
		{ Name = "STATUS", Terms = { "status", "situacao", "estado do hub", "estado do sistema" } },
		{ Name = "PLAYERS", Terms = { "jogadores", "players", "quem esta", "quem ta", "quem entrou", "quantos jogadores", "lista de players", "quem esta vivo" } },
		{ Name = "TOOLS", Terms = { "ferramentas", "gear", "tools", "inventario", "meus itens", "lista de gear", "procurar gear" } },
		{ Name = "SCAN", Terms = { "scan", "varrer", "varre", "analisa", "analise", "analisar", "investigar", "olha o mapa", "ver mapa", "o que esta acontecendo", "o que acontece", "analisar mapa", "analisar servidor", "verificar ambiente" } },
		{ Name = "DISASTER", Terms = { "desastre", "ameaca", "perigo", "tsunami", "tornado", "terremoto", "meteor", "vulcao", "enchente" } },
		{ Name = "STRATEGY", Terms = { "estrategia", "como sobreviver", "o que eu faco", "o que fazer", "me ajuda", "rota de fuga", "onde me esconder" } },
		{ Name = "HISTORY", Terms = { "historico", "logs", "registros", "ultimos eventos" } },
		{ Name = "MEMORY", Terms = { "memoria", "aprendeu o que", "padroes da sessao", "comandos frequentes" } },
	}

	local NAI_ALLOWED_INTENTS = {
		HELP = true, STATUS = true, PLAYERS = true, TOOLS = true, SCAN = true,
		DISASTER = true, STRATEGY = true, HISTORY = true, MEMORY = true,
		MEMORY_CLEAR = true, MONITOR_ON = true, MONITOR_OFF = true,
		EQUIP_LOCAL = true,
	}

	local function NAI_ClassifyIntent(raw)
		local command = NAI_Normalize(raw)
		local bestName, bestScore, bestTerms = nil, 0, {}
		for _, rule in ipairs(NAI_INTENT_RULES) do
			local score, hits = 0, {}
			for _, term in ipairs(rule.Terms) do
				if string.find(command, term, 1, true) then
					local weight = string.find(term, " ", 1, true) and 2 or 1
					score += weight
					table.insert(hits, term)
				end
			end
			if score > bestScore then
				bestName, bestScore, bestTerms = rule.Name, score, hits
			end
		end
		local confidence = bestScore > 0 and math.min(0.94, 0.50 + (0.08 * math.min(bestScore, 5))) or 0
		return {
			Name = bestName or "UNKNOWN",
			Score = bestScore,
			Confidence = confidence,
			Hits = bestTerms,
			Normalized = command,
		}
	end

	local function NAI_ExtractEquipTarget(command)
		local target = NAI_Normalize(command)
		for _, prefix in ipairs({ "equipar ", "equipa ", "colocar ferramenta ", "usar ferramenta ", "vestir ferramenta " }) do
			if string.sub(target, 1, #prefix) == prefix then
				target = string.sub(target, #prefix + 1)
				break
			end
		end
		for _, prefix in ipairs({ "minha ", "meu ", "a ", "o ", "uma ", "um " }) do
			if string.sub(target, 1, #prefix) == prefix then target = string.sub(target, #prefix + 1) end
		end
		return target:gsub("%s+", " "):gsub("^%s+", ""):gsub("%s+$", "")
	end

	local function NAI_Remember(command, intent, confidence, result)
		local entry = {
			Time = os.date("%H:%M:%S"),
			Command = tostring(command),
			Intent = tostring(intent),
			Confidence = tonumber(confidence) or 0,
			Result = tostring(result or ""),
		}
		table.insert(NexusAI.Memory, 1, entry)
		while #NexusAI.Memory > 50 do table.remove(NexusAI.Memory) end
		NexusAI.IntentStats[intent] = (NexusAI.IntentStats[intent] or 0) + 1
		NexusAI.LastAnalysis = entry
	end

	local function NAI_GetFreshScan()
		if not NexusAI.LastScan or (os.clock() - (NexusAI.LastScanAt or 0)) > 5 then
			return NAI_TripleScan()
		end
		return NexusAI.LastScan
	end

	local function NAI_GatherEvidence(intent, command)
		local evidence = { Summary = "Contexto local consultado.", Data = nil }
		if intent == "SCAN" or intent == "DISASTER" or intent == "STRATEGY" then
			evidence.Data = NAI_GetFreshScan()
			evidence.Summary = "Varredura local: " .. tostring(evidence.Data.Objects or 0) .. " objetos; " .. tostring(#(evidence.Data.Hazards or {})) .. " indicadores de perigo por nome."
		elseif intent == "PLAYERS" then
			evidence.Data = NAI_GetPlayers()
			evidence.Summary = "Lista local de jogadores: " .. tostring(#evidence.Data) .. " entradas."
		elseif intent == "TOOLS" or intent == "EQUIP_LOCAL" then
			evidence.Data = NAI_GetTools()
			evidence.Summary = "Inventario local: " .. tostring(#evidence.Data) .. " ferramentas visiveis na mochila/personagem."
		elseif intent == "STATUS" then
			evidence.Summary = "Estado do CORE e ultima varredura consultados."
		elseif intent == "MONITOR_ON" or intent == "MONITOR_OFF" then
			evidence.Summary = "Estado do monitor local: " .. (NexusAI.Monitor and "ativo" or "parado") .. "."
		elseif intent == "MEMORY" or intent == "MEMORY_CLEAR" then
			evidence.Summary = "Memoria temporaria da sessao consultada."
		elseif intent == "SERVER_ADMIN" or intent == "SERVER_GEAR" then
			evidence.Summary = "A operacao solicitada depende de permissao e codigo no servidor do jogo."
		elseif intent == "HISTORY" then
			evidence.Summary = "Registro local com " .. tostring(#NexusAI.Events) .. " eventos."
		else
			evidence.Summary = "Nenhuma fonte local especifica para esta intencao."
		end
		return evidence
	end

	local function NAI_AuthorizeIntent(intent, command)
		if intent == "SERVER_ADMIN" then
			return false, "Acao administrativa bloqueada no cliente. Controle de jogadores/eventos exige codigo autorizado no servidor do seu proprio jogo."
		elseif intent == "SERVER_GEAR" then
			return false, "Conceder ou puxar gear exige autoridade no servidor. O cliente so pode equipar uma Tool que ja esteja no seu proprio inventario."
		end
		if not NAI_ALLOWED_INTENTS[intent] then
			return false, "A intencao nao esta na lista de operacoes locais permitidas."
		end
		if intent == "EQUIP_LOCAL" then
			local target = NAI_ExtractEquipTarget(command)
			if target == "" then return false, "Informe o nome de uma ferramenta que ja esteja no seu inventario." end
			local matched = false
			for _, toolName in ipairs(NAI_GetTools()) do
				if string.find(NAI_Normalize(toolName), target, 1, true) then matched = true break end
			end
			if not matched then return false, "A ferramenta solicitada nao foi encontrada na sua mochila/personagem." end
		end
		return true, "Operacao local permitida; nenhuma acao administrativa/remota sera chamada."
	end

	local function NAI_EquipOwnTool(command)
		local target = NAI_ExtractEquipTarget(command)
		local backpack = Player:FindFirstChildOfClass("Backpack")
		local character = Player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if not humanoid then return false, "Seu personagem ainda nao possui um Humanoid ativo." end
		for _, container in ipairs({ backpack, character }) do
			if container then
				for _, object in ipairs(container:GetChildren()) do
					if object:IsA("Tool") and string.find(NAI_Normalize(object.Name), target, 1, true) then
						local ok, err = pcall(function() humanoid:EquipTool(object) end)
						if ok then return true, "Ferramenta equipada no seu proprio personagem: " .. object.Name end
						return false, "Falha ao equipar ferramenta: " .. tostring(err)
					end
				end
			end
		end
		return false, "A ferramenta nao esta mais disponivel no seu inventario."
	end

	local function NAI_SetMonitor(enabled)
		if enabled then
			if NexusAI.Monitor then return end
			NexusAI.Monitor = true
			for _, root in ipairs({ Workspace, Lighting, PlayerGui }) do
				local ok, connection = pcall(function()
					return root.DescendantAdded:Connect(function(object)
						if not NexusAI.Running or not NexusAI.Monitor then return end
						local name = NAI_Normalize(object.Name)
					if NAI_HasAny(name, NAI_HAZARDS) then
						NAI_Log("SINAL", root.Name .. ": " .. object.Name .. " [" .. object.ClassName .. "]")
					end
					end)
				end)
				if ok and connection then table.insert(NexusAI.Connections, connection) end
			end
			NAI_Log("MONITOR", "Monitor local ativado nos objetos novos de Workspace, Lighting e PlayerGui.")
		else
			NexusAI.Monitor = false
			for _, connection in ipairs(NexusAI.Connections) do pcall(function() connection:Disconnect() end) end
			table.clear(NexusAI.Connections)
			NAI_Log("MONITOR", "Monitor local interrompido.")
		end
	end

	local function NAI_MemorySummary()
		local ranked = {}
		for intent, count in pairs(NexusAI.IntentStats) do
			table.insert(ranked, { Intent = intent, Count = count })
		end
		table.sort(ranked, function(a, b) return a.Count > b.Count end)
		local lines = { "Comandos memorizados nesta sessao: " .. tostring(#NexusAI.Memory) }
		for i = 1, math.min(#ranked, 6) do
			table.insert(lines, "- " .. ranked[i].Intent .. ": " .. ranked[i].Count .. " vez(es)")
		end
		if #ranked == 0 then table.insert(lines, "- Ainda nao existem padroes registrados.") end
		if NexusAI.LastAnalysis then
			table.insert(lines, "Ultima intencao: " .. NexusAI.LastAnalysis.Intent .. " as " .. NexusAI.LastAnalysis.Time)
		end
		return table.concat(lines, "\n")
	end

	local function NAI_ExecuteIntent(intent, command, evidence)
		if intent == "HELP" then
			return "Manual do NEXUS BRAIN v2", "Exemplos: 'analisa o mapa', 'quem esta no servidor', 'lista meu gear', 'equipar espada', 'tem perigo?', 'como sobreviver?', 'vigiar', 'parar spy', 'status', 'historico', 'memoria'.\n\nO Brain usa regras locais e memoria temporaria; nao e um modelo remoto."
		elseif intent == "STATUS" then
			local scan = NexusAI.LastScan
			return "Status do NEXUS", "CORE: " .. (NexusAI.Running and "ONLINE" or "OFFLINE") .. "\nMonitor: " .. (NexusAI.Monitor and "ATIVO" or "PARADO") .. "\nUltima varredura: " .. (scan and (tostring(scan.Objects) .. " objetos") or "nao executada") .. "\nMemoria da sessao: " .. tostring(#NexusAI.Memory) .. " comando(s)\nRegistros: " .. tostring(#NexusAI.Events)
		elseif intent == "SCAN" then
			local report = evidence.Data or NAI_GetFreshScan()
			return "TRIPLE SCAN | Concluido", "Objetos verificados: " .. tostring(report.Objects) .. "\n" .. table.concat(report.Roots or {}, " | ") .. "\n\nPossiveis ameacas por nome:\n" .. NAI_FormatList(report.Hazards, 10, "Nenhum indicador encontrado.") .. "\n\nIndicadores de ferramentas:\n" .. NAI_FormatList(report.ToolHints, 8, "Nenhum indicador encontrado.") .. "\n\nAviso: nome de objeto e apenas uma pista; nao confirma um evento."
		elseif intent == "PLAYERS" then
			local lines = {}
			for _, p in ipairs(evidence.Data or {}) do
				local distance = p.Distance ~= nil and (tostring(p.Distance) .. " studs") or "distancia indisponivel"
				local health = p.Health ~= nil and (" | HP " .. tostring(p.Health)) or ""
				table.insert(lines, p.Name .. " (" .. p.Display .. ") - " .. distance .. health)
			end
			return "Player Radar", "Jogadores visiveis: " .. tostring(#lines) .. "\n" .. NAI_FormatList(lines, 20, "Nenhum jogador encontrado.")
		elseif intent == "TOOLS" then
			return "Gear Scanner", "Ferramentas no seu personagem/mochila:\n" .. NAI_FormatList(evidence.Data, 20, "Nenhuma Tool local encontrada.") .. "\n\nO scanner nao cria itens nem altera inventarios de outros jogadores."
		elseif intent == "EQUIP_LOCAL" then
			local ok, message = NAI_EquipOwnTool(command)
			return ok and "Acao local confirmada" or "Nao foi possivel equipar", message
		elseif intent == "DISASTER" then
			local report = evidence.Data or {}
			local hazards = report.Hazards or {}
			if #hazards > 0 then
				return "Disaster Brain | Indicadores encontrados", "Sinais por nome:\n" .. NAI_FormatList(hazards, 10, "Nenhum") .. "\n\nIsso nao confirma que um desastre esteja ativo. Confira os avisos e o ambiente do jogo."
			end
			return "Disaster Brain | Sem confirmacao", "Nao encontrei indicadores reconhecidos nos objetos verificados. Isso nao prova que o mapa esteja seguro; observe o ambiente e os avisos do jogo."
		elseif intent == "STRATEGY" then
			local report = evidence.Data or {}
			if #(report.Hazards or {}) > 0 then
				return "Estrategia de sobrevivencia", "Encontrei possiveis indicadores de perigo. Mantenha distancia, evite areas baixas ou instaveis e procure abrigo solido. Sinais detectados:\n" .. NAI_FormatList(report.Hazards, 8, "Nenhum") .. "\n\nAjuste a rota conforme o desastre realmente visivel."
			end
			return "Estrategia de sobrevivencia", "Sem ameaca confirmada pela varredura. Fique atento aos avisos, mantenha uma rota de fuga e evite ficar perto de estruturas instaveis."
		elseif intent == "MONITOR_ON" then
			NAI_SetMonitor(true)
			return "SPY SENSOR | Ativo", "Monitoramento local ativo. Novos objetos com nomes associados a perigos serao registrados em Workspace, Lighting e PlayerGui."
		elseif intent == "MONITOR_OFF" then
			NAI_SetMonitor(false)
			return "SPY SENSOR | Parado", "Monitoramento local interrompido e conexoes encerradas."
		elseif intent == "HISTORY" then
			local lines = {}
			for i = 1, math.min(#NexusAI.Events, 12) do
				local event = NexusAI.Events[i]
				table.insert(lines, "[" .. event.Time .. "] " .. event.Kind .. ": " .. event.Message)
			end
			return "Registro de eventos", NAI_FormatList(lines, 12, "Nenhum evento registrado.")
		elseif intent == "MEMORY" then
			return "Memoria adaptativa | Sessao atual", NAI_MemorySummary() .. "\n\nA memoria e temporaria e sera zerada ao reiniciar o script."
		elseif intent == "MEMORY_CLEAR" then
			table.clear(NexusAI.Memory)
			table.clear(NexusAI.IntentStats)
			NexusAI.LastAnalysis = nil
			return "Memoria limpa", "Padroes e comandos memorizados nesta sessao foram apagados. Os registros de eventos foram mantidos."
		end
		return "Intencao sem executor", "A intencao foi reconhecida, mas nao existe uma operacao implementada para ela."
	end

	local function NAI_ProcessCommand(raw)
		if not NexusAI.Running then NAI_Show("CORE desligado", "Reabra o HUB para iniciar o NEXUS AI.") return end
		local command = tostring(raw or "")
		if NAI_Normalize(command) == "" then return end
		NAI_Log("CMD", command)

		-- Verificacao 1/3: classificar a intencao e medir a forca do encaixe lexical.
		local analysis = NAI_ClassifyIntent(command)
		local stageOne = analysis.Name ~= "UNKNOWN"
		NAI_Log("BRAIN-1", "Intencao=" .. analysis.Name .. ", score=" .. tostring(analysis.Score))

		-- Verificacao 2/3: consultar apenas as fontes locais relevantes a intencao.
		local evidence = { Summary = "Sem consulta: intencao nao identificada.", Data = nil }
		if stageOne then
			local ok, result = pcall(NAI_GatherEvidence, analysis.Name, command)
			if ok and result then
				evidence = result
			else
				evidence.Summary = "Falha ao consultar o contexto local: " .. tostring(result)
			end
		end
		NAI_Log("BRAIN-2", evidence.Summary)

		-- Verificacao 3/3: permitir somente operacoes locais explicitamente listadas.
		local authorized, permissionReason = false, "Comando nao reconhecido; nenhuma acao executada."
		if stageOne then authorized, permissionReason = NAI_AuthorizeIntent(analysis.Name, command) end
		NAI_Log("BRAIN-3", authorized and "Permitido: " .. permissionReason or "Bloqueado: " .. permissionReason)

		local title, body
		if not stageOne then
			title = "Intencao nao reconhecida"
			body = "Ainda nao encontrei uma funcao local correspondente a: '" .. command .. "'. Tente 'ajuda' para ver exemplos."
		elseif not authorized then
			title = "Acao bloqueada pela verificacao"
			body = permissionReason
		else
			local ok, resultTitle, resultBody = pcall(NAI_ExecuteIntent, analysis.Name, command, evidence)
			if ok then
				title, body = resultTitle, resultBody
			else
				title, body = "Erro controlado", "A operacao local falhou: " .. tostring(resultTitle)
			end
		end

		local resultLabel = authorized and "permitida" or "bloqueada"
		local verification = "\n\nTRIPLA VERIFICACAO\n1. Intencao: " .. analysis.Name .. " (" .. (stageOne and "identificada" or "nao identificada") .. ")" ..
			"\n2. Evidencias: " .. evidence.Summary ..
			"\n3. Permissao: " .. resultLabel .. " - " .. permissionReason ..
			"\nConfianca heuristica: " .. tostring(math.floor(analysis.Confidence * 100)) .. "% (nao e probabilidade de um modelo treinado)."

		if analysis.Name == "MEMORY_CLEAR" then
			NexusAI.LastAnalysis = nil
		else
			NAI_Remember(command, analysis.Name, analysis.Confidence, resultLabel)
		end
		NAI_Log("BRAIN", "Resultado=" .. resultLabel .. "; intent=" .. analysis.Name)
		NAI_Show(title, tostring(body or "") .. verification)
	end

	AddInput(AITab, {
		Title = "Comando em linguagem natural",
		Desc = "Brain v2: interprete, evidencias e permissao em 3 verificacoes. Ex.: analisa o mapa, lista meu gear, equipar espada, vigiar",
		Value = "",
		Placeholder = "Diga o que deseja em linguagem natural...",
		Callback = function(value) AIInputValue = tostring(value or "") end,
	})
	AddButton(AITab, { Title = "Executar comando", Desc = "Interpreta e executa uma acao local permitida.", Callback = function() NAI_ProcessCommand(AIInputValue) end })
	AddButton(AITab, { Title = "Triple Scan agora", Desc = "Verifica Workspace, Lighting, PlayerGui e ReplicatedStorage.", Callback = NAI_Scan })
	AddButton(AITab, { Title = "Status do sistema", Callback = NAI_Status })
	AddButton(AITab, { Title = "Diagnostico do Brain v2", Desc = "Mostra a ultima intencao e a confianca heuristica.", Callback = function()
		local last = NexusAI.LastAnalysis
		local info = last and ("Ultimo comando: " .. last.Command .. "\nIntencao: " .. last.Intent .. "\nConfianca heuristica: " .. math.floor(last.Confidence * 100) .. "%\nResultado: " .. last.Result) or "Aguardando o primeiro comando."
		NAI_Show("BRAIN v2 | Diagnostico", info .. "\n\nMotor local: ativo\nMemoria da sessao: " .. #NexusAI.Memory)
	end })
	AddButton(AITab, { Title = "Memoria da sessao", Desc = "Mostra os padroes observados nesta partida.", Callback = function() NAI_Show("Memoria adaptativa", NAI_MemorySummary()) end })
	AddButton(AITab, { Title = "Limpar memoria", Desc = "Apaga padroes temporarios, mantendo os logs.", Callback = function()
		table.clear(NexusAI.Memory)
		table.clear(NexusAI.IntentStats)
		NexusAI.LastAnalysis = nil
		NAI_Log("MEMORY", "Memoria da sessao limpa pelo usuario.")
		NAI_Show("Memoria limpa", "Padroes e comandos memorizados foram apagados.")
	end })
	AddButton(AITab, { Title = "Parar monitoramento", Desc = "Encerra as conexoes do sensor local.", Callback = function() NAI_ProcessCommand("monitor off") end })
	NAI_Log("CORE", "NEXUS BRAIN v2 inicializado.")
	SetParagraph(AIStatus, "NEXUS BRAIN v2 | ONLINE", "Bem-vindo " .. Player.DisplayName .. ". Interpretacao natural, tripla verificacao e memoria local estao ativos.\nDigite ajuda para consultar os comandos.")
	NAI_Show("NEXUS AI pronto", "Ola " .. Player.DisplayName .. "! O que deseja neste server?\n\nDigite ajuda para ver os comandos disponiveis.")

	local InfoTab = AddTab(MainWindow, { Title = "Creditos", Border = true })

	AddSection(InfoTab, { Title = "Informacoes" })
	AddParagraph(InfoTab, {
		Title = "NEXUS HUB",
		Desc = "Creditos: Angel e PH\nDiscord: discord.gg/BkwDjRB4w\n\nNovidades: GK Reach (orb + bigfoot), troca de cor do campo e card de conta.",
	})
	AddButton(InfoTab, {
		Title = "Copiar link do Discord",
		Desc = "Copia o convite para a area de transferencia",
		Callback = function()
			local ok = false
			if setclipboard then ok = pcall(setclipboard, "discord.gg/BkwDjRB4w") end
			Notify({
				Title = "Discord",
				Content = ok and "Link copiado!" or "discord.gg/BkwDjRB4w",
				Duration = 3,
				Icon = ok and "check" or "info",
			})
		end,
	})

	AddSection(InfoTab, { Title = "Agradecimentos" })
	AddParagraph(InfoTab, { Title = "Equipe", Desc = "Equipe Nexus Hub" })

	ExpireKey = function()
		if Expiring then return end
		Expiring = true
		TimerStop = true
		if HotkeyConn then HotkeyConn:Disconnect() HotkeyConn = nil end
		Cfg.AutoDive, Cfg.AutoCatch, Cfg.AutoPosition = false, false, false
		pcall(DestroyMini)
		Cfg.LagOn = false
		_G.NexusLag = nil
		pcall(LAG.HideScreen) pcall(LAG.Restore)
		Cfg.ReachOn = false
		pcall(ReachSphereUpdate)
		pcall(Stop)
		pcall(function() _G.NexusVIP.Stop() end)
		ClearSavedKey()

		task.spawn(function()
			if MainWindow then
				pcall(function() MainWindow:Destroy() end)
				MainWindow = nil
			end
			task.wait(0.5)
			ShowKeySystem()
		end)
	end

	local tickN = 0
	TimerThread = task.spawn(function()
		while Alive() and not TimerStop do
			task.wait(1)
			if TimerStop or not Alive() then break end
			local remaining = GetRemainingTime()
			if remaining <= 0 then
				ExpireKey()
				break
			end
			local statusText = string.format(
				"Key: %s\nFPS: %d  |  Ping: %d ms",
				FormatTime(remaining),
				math.floor(FPS),
				GetPing()
			)

			tickN = tickN + 1
			if tickN % 2 == 0 then SetParagraph(StatusParagraph, "Sistema", statusText) end
			if tickN % 4 == 0 then
				pcall(function()
					local ball = GetBall()
					local txt = "Nenhuma bola detectada."
					if ball and Root then
						txt = string.format("Detectada a %d studs\nVelocidade: %d",
							math.floor((ball.Position - Root.Position).Magnitude),
							math.floor(ball.AssemblyLinearVelocity.Magnitude))
					end
					SetParagraph(BallStatusLabel, "Bola", txt)
				end)
			end
		end
	end)

	Player.CharacterAdded:Connect(function()
		task.wait(1)
		ClearPredict()
	end)

	SetLoadingTarget(100)

	task.delay(1.2, function()
		Notify({
			Title = "NEXUS HUB",
			Content = "Bem-vindo! K para abrir/fechar. Card de conta adicionado.",
			Duration = 6,
		})
	end)
end

_G.NexusCleanup = function()
	_G.NexusRunId = nil
	pcall(function() if _G.NexusAIStop then _G.NexusAIStop() _G.NexusAIStop = nil end end)
	TimerStop = true
	KeyShowing = false
	if HotkeyConn then pcall(function() HotkeyConn:Disconnect() end) HotkeyConn = nil end
	pcall(Stop)
	pcall(function() _G.NexusVIP.Stop() end)
	pcall(DestroyMini)
	_G.NexusLag = nil
	pcall(LAG.HideScreen) pcall(LAG.Restore)
	pcall(function() if BallCache.Conn then BallCache.Conn:Disconnect() end end)
	Cfg.ReachOn = false
	Cfg.AutoPosition = false
	pcall(function() if Humanoid then Humanoid:Move(Vector3.zero, false) end end)
	pcall(ReachSphereUpdate)
	pcall(function()
		for _, c in ipairs(DIVE.Conns) do pcall(function() c:Disconnect() end) end
		table.clear(DIVE.Conns)
	end)
	pcall(function() if LoadingConn then LoadingConn:Disconnect() LoadingConn = nil end end)
	pcall(function() if LoadingGui then LoadingGui:Destroy() LoadingGui = nil end end)
	pcall(ClearWindUI)
	pcall(function() PredictFolder:Destroy() end)
	pcall(RemoveBlur)
	pcall(RestoreFieldColor)
	pcall(function()
		local b = Lighting:FindFirstChild("NexusLoadBlur")
		if b then b:Destroy() end
	end)
	if NexusBgThread then pcall(task.cancel, NexusBgThread) NexusBgThread = nil end
end

if HasValidKey() then
	ShowLoading()
	task.wait(0.5)
	pcall(function() _G.NexusLoadHub() end)
	task.wait(0.4)
	HideLoading()
else
	ShowKeySystem()
end
