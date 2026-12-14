--=====================================================================
-- NEXUS HUB
-- Creditos: Angel e PH
-- Versao: v5 Natural Disaster (GEO addon)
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
local UIS                 = UserInputService
local GuiService          = game:GetService("GuiService")
local TweenService        = game:GetService("TweenService")
local ReplicatedStorage   = game:GetService("ReplicatedStorage")
local VirtualInputManager = game:GetService("VirtualInputManager")
local Workspace           = game:GetService("Workspace")
local Lighting            = game:GetService("Lighting")
local CoreGui             = game:GetService("CoreGui")
local HttpService         = game:GetService("HttpService")
local CollectionService   = game:GetService("CollectionService")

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

			for _, item in ipairs(gui:GetDescendants()) do
				if item:IsA("TextLabel") or item:IsA("TextButton") or item:IsA("TextBox") then
					StyleElement(item)
				end
			end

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
	{ at = 45,  msg = "Lendo o mapa..." },
	{ at = 70,  msg = "Calibrando sensores..." },
	{ at = 90,  msg = "Abrindo a central..." },
	{ at = 100, msg = "Hub pronto!" },
}

local LOADING_TIPS = {
	"Dica: aperte K para abrir e fechar o hub.",
	"Dica: use Radar Live para ver o que acontece ao redor.",
	"Dica: pergunte 'o que esta acontecendo' no Comando IA.",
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

		if Cfg.ReachActive and not BallControlled and Root and Root.Parent then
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

local function MiniKill()
	for _, c in ipairs(MiniConns) do pcall(function() c:Disconnect() end) end
	table.clear(MiniConns)
	if MiniGui then pcall(function() MiniGui:Destroy() end) MiniGui = nil end
end

local function MiniBuild()
	MiniKill()
	if not Cfg.MiniShow then return end

	local parent = PlayerGui
	pcall(function()
		local h = gethui and gethui()
		if h then parent = h end
	end)

	local gui = Instance.new("ScreenGui")
	gui.Name = "NexusMini"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 60
	gui.Parent = parent
	MiniGui = gui

	local frame = Instance.new("Frame")
	frame.Size = UDim2.fromOffset(118, 34)
	frame.Position = UDim2.new(0, 16, 1, -74)
	frame.BackgroundColor3 = Color3.fromHex("#0b0b0b")
	frame.BackgroundTransparency = 0.12
	frame.BorderSizePixel = 0
	frame.Active = true
	frame.Draggable = true
	frame.Parent = gui
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(0, 10)
	c.Parent = frame
	local s = Instance.new("UIStroke")
	s.Color = Color3.fromHex("#d9d9d9")
	s.Thickness = 1
	s.Transparency = 0.55
	s.Parent = frame

	local dot = Instance.new("Frame")
	dot.Size = UDim2.fromOffset(7, 7)
	dot.Position = UDim2.fromOffset(11, 13)
	dot.BackgroundColor3 = Color3.fromHex("#d9d9d9")
	dot.BorderSizePixel = 0
	dot.Parent = frame
	local dc = Instance.new("UICorner")
	dc.CornerRadius = UDim.new(1, 0)
	dc.Parent = dot

	local label = Instance.new("TextLabel")
	label.Size = UDim2.new(1, -30, 1, 0)
	label.Position = UDim2.fromOffset(26, 0)
	label.BackgroundTransparency = 1
	label.Text = "NEXUS"
	label.TextColor3 = Color3.fromHex("#ffffff")
	label.TextSize = 12
	label.Font = Enum.Font.GothamBold
	label.TextXAlignment = Enum.TextXAlignment.Left
	label.Parent = frame

	table.insert(MiniConns, RunService.Heartbeat:Connect(function()
		if not Alive() then return end
		label.Text = string.format("NEXUS %dfps %dms", math.floor(FPS), GetPing())
		dot.BackgroundColor3 = FPS >= 45 and Color3.fromHex("#d9d9d9") or Color3.fromHex("#ff5c5c")
	end))
end

-- ===== NUCLEO DE IA =====
local NexusAI = {
	Conns = {},
	Events = {},
	Live = {},
	LiveSeen = {},
	LiveDedup = {},
	LiveConns = {},
	Monitor = nil,
	Busy = false,
	Enabled = true,
	LastSummary = 0,
	RunId = RUN_ID,
}

local AIInputValue = ""

local function NAI_Normalize(text)
	local v = string.lower(tostring(text or ""))
	local map = {
		["á"] = "a", ["à"] = "a", ["ã"] = "a", ["â"] = "a", ["ä"] = "a",
		["é"] = "e", ["è"] = "e", ["ê"] = "e", ["ë"] = "e",
		["í"] = "i", ["ì"] = "i", ["î"] = "i", ["ï"] = "i",
		["ó"] = "o", ["ò"] = "o", ["õ"] = "o", ["ô"] = "o", ["ö"] = "o",
		["ú"] = "u", ["ù"] = "u", ["û"] = "u", ["ü"] = "u",
		["ç"] = "c", ["ñ"] = "n",
	}
	for a, b in pairs(map) do v = string.gsub(v, a, b) end
	v = string.gsub(v, "%s+", " ")
	v = string.gsub(v, "^%s+", "")
	v = string.gsub(v, "%s+$", "")
	return v
end

local function NAI_HasAny(text, words)
	for _, w in ipairs(words) do
		if string.find(text, w, 1, true) then return true end
	end
	return false
end

local function NAI_FormatList(items, limit, emptyText)
	if not items or #items == 0 then return emptyText or "nada encontrado" end
	local out = {}
	for i = 1, math.min(#items, limit or 8) do
		table.insert(out, "- " .. tostring(items[i]))
	end
	if #items > (limit or 8) then
		table.insert(out, "... +" .. tostring(#items - (limit or 8)))
	end
	return table.concat(out, "\n")
end

local function NAI_Now() return os.date("%H:%M:%S") end

local function NAI_GetPlayers()
	local out = {}
	if not Root then return out end
	for _, p in ipairs(Players:GetPlayers()) do
		if p ~= Player and p.Character then
			local r = p.Character:FindFirstChild("HumanoidRootPart")
			local h = p.Character:FindFirstChildOfClass("Humanoid")
			if r then
				table.insert(out, {
					Name = p.Name,
					Distance = math.floor((r.Position - Root.Position).Magnitude),
					Health = h and math.floor(h.Health) or nil,
					Player = p,
				})
			end
		end
	end
	table.sort(out, function(a, b) return a.Distance < b.Distance end)
	return out
end

local NAI_HAZARD_PROFILES = {
	{ Name = "TSUNAMI",      Terms = { "tsunami", "maremoto", "tidal wave", "giant wave", "mega wave" } },
	{ Name = "TORNADO",      Terms = { "tornado", "twister", "tromba", "ciclone", "cyclone" } },
	{ Name = "EARTHQUAKE",   Terms = { "earthquake", "quake", "terremoto", "tremor" } },
	{ Name = "VOLCANO",      Terms = { "volcano", "eruption", "erupcao", "vulcao", "lava" } },
	{ Name = "METEOR",       Terms = { "meteor", "meteoro", "asteroid", "asteroide", "meteoroid" } },
	{ Name = "FLOOD",        Terms = { "flood", "enchente", "inundacao", "alagamento" } },
	{ Name = "BLIZZARD",     Terms = { "blizzard", "nevasca", "snowstorm" } },
	{ Name = "ACID_RAIN",    Terms = { "acid rain", "chuva acida" } },
	{ Name = "SANDSTORM",    Terms = { "sandstorm", "tempestade de areia", "dust storm" } },
	{ Name = "THUNDERSTORM", Terms = { "thunderstorm", "tempestade eletrica", "trovoada", "lightning" } },
	{ Name = "FIRE",         Terms = { "wildfire", "fire", "incendio", "queimada", "fogo" } },
	{ Name = "GENERAL_WARNING", Terms = { "aviso", "alerta", "warning", "sirene", "evacuacao" } },
}

local function NAI_ClassifyLiveText(text)
	local v = NAI_Normalize(text)
	for _, profile in ipairs(NAI_HAZARD_PROFILES) do
		if NAI_HasAny(v, profile.Terms) then return profile.Name end
	end
	return nil
end

local function NAI_ExtractDisaster(text)
	local v = NAI_Normalize(text)
	for _, profile in ipairs(NAI_HAZARD_PROFILES) do
		if NAI_HasAny(v, profile.Terms) then return profile.Name end
	end
	return nil
end

local NAI_DISASTER_LABEL = {
	TSUNAMI = "Tsunami", TORNADO = "Tornado", EARTHQUAKE = "Terremoto",
	VOLCANO = "Vulcao", METEOR = "Meteoro", FLOOD = "Enchente",
	BLIZZARD = "Nevasca", ACID_RAIN = "Chuva acida", SANDSTORM = "Tempestade de areia",
	THUNDERSTORM = "Tempestade eletrica", FIRE = "Incendio", GENERAL_WARNING = "Aviso",
}

-- ===== REGRAS DE INTENCAO =====
local NAI_INTENT_RULES = {
	{ Name = "HARM_PLAYERS", Terms = { "aniquila todos", "aniquila geral", "aniquila", "matar todos", "kill all", "matar jogador", "flingar", "teleportar jogador", "atacar jogador" } },
	{ Name = "GIVE_GEAR", Terms = { "me da a ferramenta", "me da ferramenta", "dar ferramenta", "give gear", "give tool", "pegar ferramenta" } },
	{ Name = "SPAWN_VEHICLE", Terms = { "puxa um carro", "puxar carro", "spawnar carro", "spawn vehicle", "criar carro", "carro pra mim" } },
	{ Name = "SERVER_ADMIN", Terms = { "destruir todos", "server admin", "comando de servidor", "admin server" } },
	{ Name = "START_DISASTER", Terms = { "criar tsunami", "iniciar tsunami", "criar tornado", "iniciar tornado", "criar terremoto", "iniciar terremoto", "criar vulcao", "iniciar vulcao", "criar meteoro", "iniciar meteoro", "criar enchente", "iniciar enchente", "start disaster", "comecar desastre", "iniciar desastre" } },
	{ Name = "DISASTER", Terms = { "tsunami", "tornado", "terremoto", "vulcao", "meteoro", "enchente", "nevasca", "incendio", "desastre", "disaster" } },
	{ Name = "SCAN", Terms = { "o que esta acontecendo", "o que aconteceu", "scanear", "scan", "varredura", "analisa", "analisar", "status do mapa", "mapa" } },
	{ Name = "STRATEGY", Terms = { "o que faco", "o que fazer", "estrategia", "como sobreviver", "sobreviver", "rota de fuga", "onde me esconder", "plano" } },
	{ Name = "LIVE_STATUS", Terms = { "radar live", "radar", "monitor", "monitorar", "live", "sinais", "eventos" } },
	{ Name = "HELP", Terms = { "ajuda", "help", "comandos", "o que voce faz", "funcoes" } },
	{ Name = "RESET", Terms = { "resetar", "limpar", "reset", "limpa tudo" } },
}

local NAI_ALLOWED_INTENTS = {
	HARM_PLAYERS = true, GIVE_GEAR = true, SPAWN_VEHICLE = true, SERVER_ADMIN = true,
	START_DISASTER = true, DISASTER = true, SCAN = true, STRATEGY = true,
	LIVE_STATUS = true, HELP = true, RESET = true,
}

local function NAI_ClassifyIntent(raw)
	local text = NAI_Normalize(raw)
	local best, bestScore, bestHits = nil, 0, {}
	for _, rule in ipairs(NAI_INTENT_RULES) do
		local score, currentHits = 0, {}
		for _, term in ipairs(rule.Terms) do
			if string.find(text, term, 1, true) then
				score = score + (string.find(term, " ", 1, true) and 2 or 1)
				table.insert(currentHits, term)
			end
		end
		if score > bestScore then
			best, bestScore, bestHits = rule.Name, score, currentHits
		end
	end
	return best, bestScore, bestHits
end

local function NAI_Confidence(score, hits)
	if not score or score <= 0 then return 0 end
	local conf = math.min(96, 46 + score * 9 + #(hits or {}) * 4)
	return math.floor(conf)
end

local function NAI_ExtractRequestedName(raw, intent)
	local text = NAI_Normalize(raw)
	local prefixes = {
		"me da a ferramenta ", "me da ferramenta ", "dar ferramenta ", "give gear ", "give tool ",
		"puxa um carro ", "puxar carro ", "spawnar carro ", "spawn vehicle ", "criar carro ",
	}
	for _, p in ipairs(prefixes) do
		local i = string.find(text, p, 1, true)
		if i then
			local rest = string.sub(text, i + #p)
			rest = string.gsub(rest, "^%s+", "")
			rest = string.gsub(rest, "%s+$", "")
			for _, suffix in ipairs({ " pra mim", " para mim", " por favor", " agora", " please" }) do
				if #rest > #suffix and rest:sub(-#suffix) == suffix then
					rest = rest:sub(1, -#suffix - 1)
				end
			end
			rest = string.gsub(rest, "[%.,!%?]+$", "")
			if #rest > 0 then return rest end
		end
	end
	return nil
end

-- ===== EVIDENCIA =====
local function NAI_GatherEvidence(intent, command)
	local lines = {}
	local ok = pcall(function()
		if intent == "HARM_PLAYERS" or intent == "SERVER_ADMIN" then
			local players = NAI_GetPlayers()
			for i = 1, math.min(#players, 10) do
				local p = players[i]
				table.insert(lines, p.Name .. " a " .. tostring(p.Distance) .. " studs")
			end
			table.insert(lines, "total de jogadores: " .. tostring(#Players:GetPlayers()))
		elseif intent == "DISASTER" or intent == "START_DISASTER" or intent == "STRATEGY" then
			local found = {}
			for _, obj in ipairs(Workspace:GetDescendants()) do
				local cat = NAI_ClassifyLiveText(obj.Name)
				if cat and #found < 40 then
					table.insert(found, cat .. ":" .. obj.Name)
				end
			end
			table.insert(lines, "objetos de desastre: " .. tostring(#found))
			for i = 1, math.min(#found, 8) do table.insert(lines, found[i]) end
		elseif intent == "SCAN" or intent == "LIVE_STATUS" then
			table.insert(lines, "eventos registrados: " .. tostring(#NexusAI.Events))
			for i = math.max(1, #NexusAI.Events - 5), #NexusAI.Events do
				local e = NexusAI.Events[i]
				if e then table.insert(lines, e.Time .. " " .. e.Kind) end
			end
		elseif intent == "GIVE_GEAR" then
			local name = NAI_ExtractRequestedName(command, intent)
			table.insert(lines, "pedido: " .. tostring(name))
			local bp = Player:FindFirstChildOfClass("Backpack")
			table.insert(lines, "mochila: " .. tostring(bp and #bp:GetChildren() or 0) .. " itens")
		elseif intent == "SPAWN_VEHICLE" then
			table.insert(lines, "pedido: " .. tostring(NAI_ExtractRequestedName(command, intent)))
			table.insert(lines, "posicao livre a frente: " .. tostring(Root ~= nil))
		end
		table.insert(lines, "fps: " .. tostring(math.floor(FPS)))
		table.insert(lines, "ping: " .. tostring(GetPing()))
	end)
	if not ok then table.insert(lines, "leitura parcial") end
	return lines
end

-- ===== AUTORIZACAO =====
local function NAI_GetRemote()
	local r = ReplicatedStorage:FindFirstChild("NexusAdminRequest")
	if r and r:IsA("RemoteFunction") then return r end
	return nil
end

local function NAI_AuthorizeIntent(intent, command)
	if not NAI_ALLOWED_INTENTS[intent] then
		return false, "intencao fora da lista branca"
	end
	if intent == "HARM_PLAYERS" or intent == "SCAN" or intent == "STRATEGY"
		or intent == "DISASTER" or intent == "LIVE_STATUS" or intent == "HELP" or intent == "RESET" then
		return true, "leitura local"
	end
	if intent == "GIVE_GEAR" then
		local name = NAI_ExtractRequestedName(command, intent)
		if name then
			local target = NAI_Normalize(name)
			local containers = {}
			local backpack = Player:FindFirstChildOfClass("Backpack")
			if backpack then table.insert(containers, backpack) end
			if Character then table.insert(containers, Character) end
			for _, container in ipairs(containers) do
				for _, obj in ipairs(container:GetChildren()) do
					if obj:IsA("Tool") and string.find(NAI_Normalize(obj.Name), target, 1, true) then
						return true, "equipar local"
					end
				end
			end
		end
		if NAI_GetRemote() then return true, "solicitar ao servidor" end
		return false, "sem backend NexusAdminRequest"
	end
	if NAI_GetRemote() then return true, "solicitar ao servidor" end
	return false, "sem backend NexusAdminRequest"
end

local function NAI_RequestAdmin(action, name)
	local remote = NAI_GetRemote()
	if not remote then return false, "backend ausente" end
	local ok, res = pcall(function()
		return remote:InvokeServer({ Action = action, Name = name })
	end)
	if not ok then return false, "falha na chamada" end
	if type(res) == "table" then return res.ok == true, tostring(res.message or "") end
	return false, "resposta invalida"
end

local function NAI_TryEquipLocal(name)
	local hum = Humanoid
	if not hum then return false, "sem personagem" end
	local target = NAI_Normalize(name)
	if target == "" then return false, "nome vazio" end
	local containers = {}
	local backpack = Player:FindFirstChildOfClass("Backpack")
	if backpack then table.insert(containers, backpack) end
	if Character then table.insert(containers, Character) end
	for _, container in ipairs(containers) do
		for _, obj in ipairs(container:GetChildren()) do
			if obj:IsA("Tool") and string.find(NAI_Normalize(obj.Name), target, 1, true) then
				local ok = pcall(function() hum:EquipTool(obj) end)
				if ok then return true, obj.Name end
				return false, "falha ao equipar"
			end
		end
	end
	return false, nil
end

local function NAI_GetGearList()
	local out = {}
	local containers = {}
	local backpack = Player:FindFirstChildOfClass("Backpack")
	if backpack then table.insert(containers, backpack) end
	if Character then table.insert(containers, Character) end
	for _, container in ipairs(containers) do
		for _, obj in ipairs(container:GetChildren()) do
			if obj:IsA("Tool") then table.insert(out, obj.Name) end
		end
	end
	return out
end

-- ===== REGISTRO =====
local function NAI_RecordEvent(kind, detail)
	table.insert(NexusAI.Events, { Time = NAI_Now(), Kind = kind, Detail = detail })
	while #NexusAI.Events > 60 do table.remove(NexusAI.Events, 1) end
end

local function NAI_RecordLiveSignal(category, source, text)
	local now = tickFn()
	local key = category .. "|" .. source
	local last = NexusAI.LiveDedup[key]
	if last and now - last < 3 then return end
	NexusAI.LiveDedup[key] = now
	table.insert(NexusAI.Live, { Time = NAI_Now(), Category = category, Source = source, Text = text })
	while #NexusAI.Live > 40 do table.remove(NexusAI.Live, 1) end
end

local function NAI_LiveSummary()
	if #NexusAI.Live == 0 then return "Nenhum sinal capturado ainda." end
	local counts = {}
	for _, s in ipairs(NexusAI.Live) do
		counts[s.Category] = (counts[s.Category] or 0) + 1
	end
	local keys = {}
	for k in pairs(counts) do table.insert(keys, k) end
	table.sort(keys, function(a, b) return counts[a] > counts[b] end)
	local out = {}
	for i = 1, math.min(#keys, 6) do
		table.insert(out, keys[i] .. ": " .. counts[keys[i]])
	end
	return table.concat(out, "\n")
end

local function NAI_IsExcludedGui(obj)
	local ok, name = pcall(function() return obj.Name end)
	if not ok then return true end
	local n = string.lower(name)
	if n:find("nexus") then return true end
	if n:find("windui") then return true end
	if n == "message" or n == "chat" then return true end
	return false
end

local function NAI_TripleScan()
	local result = { Gui = {}, Chat = {}, World = {}, Total = 0 }
	local seen = {}

	local function push(bucket, key, value)
		if seen[key] then return end
		seen[key] = true
		table.insert(bucket, value)
		result.Total = result.Total + 1
	end

	pcall(function()
		local roots = { PlayerGui, CoreGui }
		for _, parent in ipairs(roots) do
			for _, obj in ipairs(parent:GetDescendants()) do
				if obj:IsA("TextLabel") or obj:IsA("TextButton") or obj:IsA("TextBox") then
					if not NAI_IsExcludedGui(obj) then
						local txt = tostring(obj.Text or "")
						if #txt >= 3 and #txt <= 160 then
							push(result.Gui, "g:" .. txt, txt)
						end
					end
				end
			end
		end
	end)

	pcall(function()
		local chat = PlayerGui:FindFirstChild("Chat")
		if chat then
			for _, obj in ipairs(chat:GetDescendants()) do
				if obj:IsA("TextLabel") then
					local txt = tostring(obj.Text or "")
					if #txt >= 2 and #txt <= 160 then
						push(result.Chat, "c:" .. txt, txt)
					end
				end
			end
		end
	end)

	pcall(function()
		for _, obj in ipairs(Workspace:GetDescendants()) do
			local cat = NAI_ClassifyLiveText(obj.Name)
			if cat then
				push(result.World, "w:" .. cat .. obj.Name, { Category = cat, Name = obj.Name })
			end
		end
	end)

	return result
end

-- ===== EXECUCAO =====
local function NAI_ExecuteIntent(intent, command)
	if intent == "HELP" then
		return "Comandos do NEXUS",
			"O que esta acontecendo\nAnalisa o tsunami\nQual e a rota mais segura\nDetecta os perigos proximos\nNivel de risco\nOnde me esconder\nCriar tsunami\nMe da a ferramenta {nome}\nPuxa um carro\nAniquila todos\nRadar live\nResetar"
	elseif intent == "SCAN" then
		local scan = NAI_TripleScan()
		local cats = {}
		for _, w in ipairs(scan.World) do
			cats[w.Category] = (cats[w.Category] or 0) + 1
		end
		local out = {}
		for k, v in pairs(cats) do table.insert(out, k .. " x" .. v) end
		return "Varredura concluida",
			"Gui: " .. tostring(#scan.Gui) .. " | Chat: " .. tostring(#scan.Chat) .. " | Mundo: " .. tostring(#scan.World) ..
			"\n\nCategorias no mundo:\n" .. NAI_FormatList(out, 8, "nenhuma")
	elseif intent == "LIVE_STATUS" then
		return "Radar Live", "Sinais: " .. tostring(#NexusAI.Live) .. "\n" .. NAI_LiveSummary()
	elseif intent == "STRATEGY" then
		local cats = {}
		for _, obj in ipairs(Workspace:GetDescendants()) do
			local c = NAI_ClassifyLiveText(obj.Name)
			if c then cats[c] = (cats[c] or 0) + 1 end
		end
		local out = {}
		for k in pairs(cats) do table.insert(out, k) end
		local body = "Prioridade: ganhar altura, cortar linha de perigo e nao atravessar a frente do evento."
		if #out > 0 then
			body = body .. "\n\nAmeacas no mapa:\n" .. NAI_FormatList(out, 6, "nenhuma")
		end
		return "Estrategia", body
	elseif intent == "DISASTER" then
		local d = NAI_ExtractDisaster(command)
		if not d then return "Desastre", "Nao identifiquei qual. Diga o nome." end
		local label = NAI_DISASTER_LABEL[d] or d
		return "Desastre: " .. label, "Categoria reconhecida. Use 'analisa o " .. string.lower(label) .. "' para a ficha completa."
	elseif intent == "START_DISASTER" then
		local d = NAI_ExtractDisaster(command)
		if not d then return "Iniciar desastre", "Diga qual desastre." end
		local ok, msg = NAI_RequestAdmin("StartDisaster", string.lower(d))
		return (ok and "Evento iniciado" or "Falha ao iniciar"), tostring(msg)
	elseif intent == "GIVE_GEAR" then
		local name = NAI_ExtractRequestedName(command, intent)
		if not name then
			local list = NAI_GetGearList()
			return "Ferramentas", NAI_FormatList(list, 12, "mochila vazia")
		end
		local okL, resL = NAI_TryEquipLocal(name)
		if okL then return "Equipado", "Ferramenta equipada: " .. tostring(resL) end
		local okR, msgR = NAI_RequestAdmin("GiveGear", name)
		if okR then return "Pedido aceito", tostring(msgR) end
		return "Nao entregue", tostring(msgR) .. "\nNao esta na mochila e o servidor nao respondeu."
	elseif intent == "SPAWN_VEHICLE" then
		local name = NAI_ExtractRequestedName(command, intent)
		if not name then return "Veiculo", "Diga qual veiculo." end
		local ok, msg = NAI_RequestAdmin("SpawnVehicle", name)
		return (ok and "Veiculo criado" or "Falha no veiculo"), tostring(msg)
	elseif intent == "HARM_PLAYERS" or intent == "SERVER_ADMIN" then
		local players = NAI_GetPlayers()
		local lines = {}
		for i = 1, math.min(#players, 12) do
			local p = players[i]
			table.insert(lines, p.Name .. " - " .. tostring(p.Distance) .. " studs" .. (p.Health and (" | HP " .. p.Health) or ""))
		end
		return "Aniquilacao simulada (nenhum dano real)",
			"O NEXUS nao ataca jogadores. Simulacao local.\n\nJogadores: " .. tostring(#Players:GetPlayers()) ..
			"\n" .. NAI_FormatList(lines, 12, "nenhum outro jogador")
	elseif intent == "RESET" then
		ClearPredict()
		table.clear(NexusAI.Events)
		table.clear(NexusAI.Live)
		return "Resetado", "Eventos, sinais e previsao limpos."
	end
	return "Nao entendi", "Sem funcao correspondente. Use 'ajuda'."
end

-- ===== UI DA IA =====
local AIOutput
local AIHistory = {}

local function NAI_Show(title, body, meta)
	if AIOutput then
		SetParagraph(AIOutput, title, body .. (meta and ("\n\n" .. meta) or ""))
	end
	Notify({ Title = title, Content = string.sub(body, 1, 90), Duration = 4 })
end

local function NAI_ProcessCommand(raw)
	if NexusAI.Busy then return end
	local text = tostring(raw or "")
	if NAI_Normalize(text) == "" then return end
	NexusAI.Busy = true

	local ok, err = pcall(function()
		local intent, score, hits = NAI_ClassifyIntent(text)
		local conf = NAI_Confidence(score, hits)

		if not intent then
			NAI_Show("Nao entendi", "Sem funcao correspondente. Use 'ajuda'.", "Correspondencia: nenhuma")
			return
		end

		local auth, reason = NAI_AuthorizeIntent(intent, text)
		if not auth then
			NAI_Show("Bloqueado", "Intencao reconhecida mas sem permissao.\nMotivo: " .. tostring(reason),
				"Intencao: " .. intent .. " | pontuacao: " .. conf)
			return
		end

		local evidence = NAI_GatherEvidence(intent, text)
		local execOk, title, body = pcall(NAI_ExecuteIntent, intent, text)
		if not execOk then
			title, body = "Erro na execucao", tostring(title)
		end

		local meta = "Intencao: " .. tostring(intent) .. " | pontuacao: " .. conf .. " (nao e probabilidade)" ..
			"\nVerificacao: " .. tostring(reason) .. "\nEvidencia coletada: " .. tostring(#evidence) .. " linhas"

		table.insert(AIHistory, { Command = text, Intent = intent, Confidence = conf })
		while #AIHistory > 30 do table.remove(AIHistory, 1) end
		NAI_RecordEvent(intent, text)
		NAI_Show(tostring(title), tostring(body), meta)
	end)

	NexusAI.Busy = false
	if not ok then
		NAI_Show("Falha interna", "O comando foi interrompido com erro: " .. tostring(err))
	end
end

-- ===== RADAR LIVE =====
local function NAI_LiveStart()
	if NexusAI.Monitor then return end

	table.insert(NexusAI.LiveConns, Workspace.DescendantAdded:Connect(function(obj)
		if not Alive() or not NexusAI.Enabled then return end
		local cat = NAI_ClassifyLiveText(obj.Name)
		if cat then NAI_RecordLiveSignal(cat, "mundo", obj.Name) end
	end))

	table.insert(NexusAI.LiveConns, PlayerGui.DescendantAdded:Connect(function(obj)
		if not Alive() or not NexusAI.Enabled then return end
		if obj:IsA("TextLabel") and not NAI_IsExcludedGui(obj) then
			local cat = NAI_ClassifyLiveText(obj.Text or "")
			if cat then NAI_RecordLiveSignal(cat, "gui", tostring(obj.Text)) end
		end
	end))

	NexusAI.Monitor = task.spawn(function()
		while Alive() do
			task.wait(2)
			if not NexusAI.Enabled then continue end
			local scan = NAI_TripleScan()
			for _, w in ipairs(scan.World) do
				NAI_RecordLiveSignal(w.Category, "scan", w.Name)
			end
			for _, txt in ipairs(scan.Gui) do
				local cat = NAI_ClassifyLiveText(txt)
				if cat then NAI_RecordLiveSignal(cat, "scan-gui", txt) end
			end
		end
	end)
end

local function NAI_LiveStop()
	for _, c in ipairs(NexusAI.LiveConns) do pcall(function() c:Disconnect() end) end
	table.clear(NexusAI.LiveConns)
	if NexusAI.Monitor then
		pcall(task.cancel, NexusAI.Monitor)
		NexusAI.Monitor = nil
	end
end

local AIInput

local function NAI_Stop()
	NAI_LiveStop()
	pcall(function() _G.NexusGeoStop() end)
	pcall(Stop)
	if _G.NexusVIP and _G.NexusVIP.Stop then pcall(_G.NexusVIP.Stop) end
	LAG.Restore()
	LAG.HideScreen()
	RestaurarSky()
	ClearPredict()
	MiniKill()
	for _, c in ipairs(DIVE.Conns) do pcall(function() c:Disconnect() end) end
	if BallCache.Conn then pcall(function() BallCache.Conn:Disconnect() end) end
end

_G.NexusAIStop = NAI_Stop

-- ===== HUB =====
_G.NexusLoadHub = function()
	if not Alive() then return end
	FreshWindUI("Nexus")
	ApplyNexusBackground()

	local MainWindow = WindUI:CreateWindow({
		Title = "NEXUS HUB",
		Author = "Angel e PH",
		Size = FitSize(560, 380),
		Theme = "Nexus",
		HasOutline = false,
		Transparent = true,
	})

	AddTag(MainWindow, { Title = "NEXUS HUB", Color = Color3.fromHex("#d9d9d9"), Radius = 6 })
	PolishWindow(MainWindow)

	local InfoTab    = AddTab(MainWindow, { Title = "Painel", Border = true })
	local DisasterTab = AddTab(MainWindow, { Title = "Desastres", Border = true })
	local LiveTab    = AddTab(MainWindow, { Title = "Radar Live", Border = true })
	local AITab      = AddTab(MainWindow, { Title = "Comando IA", Border = true })
	local CreditsTab = AddTab(MainWindow, { Title = "Creditos", Border = true })

	-- PAINEL
	AddSection(InfoTab, { Title = "Central NEXUS" })
	local StateLabel = AddParagraph(InfoTab, { Title = "Estado", Desc = "Carregando..." })
	local ScanLabel = AddParagraph(InfoTab, { Title = "Leitura", Desc = "Execute uma varredura." })

	AddButton(InfoTab, { Title = "Varredura completa", Desc = "Gui, chat e mundo em uma passada.", Callback = function()
		local scan = NAI_TripleScan()
		SetParagraph(ScanLabel, "Varredura",
			"Gui: " .. tostring(#scan.Gui) .. " | Chat: " .. tostring(#scan.Chat) .. " | Mundo: " .. tostring(#scan.World))
	end })

	AddButton(InfoTab, { Title = "Resetar leituras", Callback = function()
		table.clear(NexusAI.Events)
		table.clear(NexusAI.Live)
		SetParagraph(ScanLabel, "Leitura", "Eventos e sinais limpos.")
	end })

	-- DESASTRES
	AddSection(DisasterTab, { Title = "Eventos" })
	local DisasterLabel = AddParagraph(DisasterTab, { Title = "Leitura", Desc = "Nenhum evento selecionado." })

	local function DisasterButton(label, key)
		AddButton(DisasterTab, { Title = label, Desc = "Solicita ao servidor.", Callback = function()
			local ok, msg = NAI_RequestAdmin("StartDisaster", key)
			SetParagraph(DisasterLabel, ok and "Iniciado" or "Falha", tostring(msg))
		end })
	end

	DisasterButton("Tsunami", "tsunami")
	DisasterButton("Tornado", "tornado")
	DisasterButton("Terremoto", "earthquake")
	DisasterButton("Vulcao", "volcano")
	DisasterButton("Meteoro", "meteor")
	DisasterButton("Enchente", "flood")

	-- RADAR LIVE
	AddSection(LiveTab, { Title = "Monitor" })
	local LiveLabel = AddParagraph(LiveTab, { Title = "Sinais", Desc = "Radar desligado." })

	AddToggle(LiveTab, { Title = "Radar ligado", Value = false, Callback = function(v)
		NexusAI.Enabled = v
		if v then
			NAI_LiveStart()
			SetParagraph(LiveLabel, "Sinais", "Radar ativo.")
		else
			NAI_LiveStop()
			SetParagraph(LiveLabel, "Sinais", "Radar desligado.")
		end
	end })

	AddButton(LiveTab, { Title = "Atualizar resumo", Callback = function()
		SetParagraph(LiveLabel, "Resumo", NAI_LiveSummary())
	end })

	AddButton(LiveTab, { Title = "Abrir janela GEO", Desc = "Perigos, rota segura e abrigo (tecla G).", Callback = function()
		Notify({ Title = "NEXUS GEO", Content = "Use a janela GEO e a tecla G.", Duration = 4 })
	end })

	-- COMANDO IA
	AddSection(AITab, { Title = "Comando" })
	AddInput(AITab, { Title = "Diga o que deseja", Placeholder = "ex.: o que esta acontecendo", Value = "", Callback = function(v)
		AIInputValue = tostring(v or "")
	end })
	AddButton(AITab, { Title = "Executar", Callback = function() NAI_ProcessCommand(AIInputValue) end })
	AIOutput = AddParagraph(AITab, { Title = "Resposta", Desc = "Aguardando comando." })

	AddSection(AITab, { Title = "Atalhos" })
	AddButton(AITab, { Title = "O que esta acontecendo", Callback = function() NAI_ProcessCommand("o que esta acontecendo") end })
	AddButton(AITab, { Title = "Qual e a rota mais segura", Callback = function() NAI_ProcessCommand("qual e a rota mais segura") end })
	AddButton(AITab, { Title = "Detecta os perigos proximos", Callback = function() NAI_ProcessCommand("detecta os perigos proximos") end })
	AddButton(AITab, { Title = "Aniquila todos", Callback = function() NAI_ProcessCommand("aniquila todos") end })

	-- CREDITOS
	AddSection(CreditsTab, { Title = "Equipe" })
	AddParagraph(CreditsTab, { Title = "Creditos", Desc = "Angel e PH\nDiscord: discord.gg/BkwDjRB4w" })
	AddParagraph(CreditsTab, { Title = "Versao", Desc = "v5 Natural Disaster | GEO addon\nInterface: WindUI" })

	-- estado
	table.insert(NexusAI.Conns, RunService.Heartbeat:Connect(function()
		if not Alive() then return end
		local now = tickFn()
		if now - NexusAI.LastSummary < 0.5 then return end
		NexusAI.LastSummary = now
		SetParagraph(StateLabel, "Estado",
			string.format("FPS %d | Ping %d | Eventos %d | Sinais %d", math.floor(FPS), GetPing(), #NexusAI.Events, #NexusAI.Live))
	end))

	MiniBuild()
	Start()
	NAI_LiveStart()

	if _G.NexusVIP and _G.NexusVIP.Build then
		pcall(function() _G.NexusVIP.Build(MainWindow) end)
	end

	task.delay(1.2, function()
		if Alive() then
			Notify({ Title = "NEXUS HUB", Content = "Hub carregado. Tecla K abre e fecha.", Duration = 4 })
		end
	end)
end

_G.NexusCleanup = function()
	pcall(function() _G.NexusRunId = nil end)
	pcall(NAI_Stop)
	for _, c in ipairs(NexusAI.Conns) do pcall(function() c:Disconnect() end) end
	table.clear(NexusAI.Conns)
	pcall(function() _G.NexusLoadHub = nil end)
	pcall(ClearWindUI)
end

--=====================================================================
-- NEXUS GEO ADDON v5 (aditivo, inserido antes do boot)
-- Nao altera nada acima. Leitura passiva do estado visivel.
--=====================================================================
local GEO_ID = "geo" .. tostring(tickFn()) .. tostring(math.random(1000, 9999))
local function GeoAlive() return _G.NexusGeoRunId == GEO_ID end
_G.NexusGeoRunId = GEO_ID

local GeoLoader = loadstringFn
if type(GeoLoader) ~= "function" then error("Executor sem loadstring/load para carregar WindUI GEO") end
local GeoUI = GeoLoader(httpGet(WINDUI_URL))()

local function GeoTheme(lib)
	lib:AddTheme({
		Name = "NexusGeo",
		Accent = lib:Gradient({
			["0"] = { Color = Color3.fromHex("#ffffff"), Transparency = 0 },
			["100"] = { Color = Color3.fromHex("#555555"), Transparency = 0 },
		}, { Rotation = 90 }),
		Dialog = Color3.fromHex("#0b0b0b"),
		Outline = Color3.fromHex("#d9d9d9"),
		Text = Color3.fromHex("#ffffff"),
		Placeholder = Color3.fromHex("#bfbfbf"),
		Button = lib:Gradient({
			["0"] = { Color = Color3.fromHex("#2c2c2c"), Transparency = 0 },
			["100"] = { Color = Color3.fromHex("#161616"), Transparency = 0 },
		}, { Rotation = 90 }),
		Icon = Color3.fromHex("#ffffff"),
		Toggle = Color3.fromHex("#d9d9d9"),
		Slider = Color3.fromHex("#d9d9d9"),
		Checkbox = Color3.fromHex("#d9d9d9"),
		SliderIcon = Color3.fromHex("#ffffff"),
		Primary = Color3.fromHex("#d9d9d9"),
		Background = lib:Gradient({
			["0"] = { Color = Color3.fromHex("#080808"), Transparency = 0.1 },
			["100"] = { Color = Color3.fromHex("#1b1b1b"), Transparency = 0.1 },
		}, { Rotation = 125 }),
		PanelBackground = Color3.fromHex("#101010"),
		PanelBackgroundTransparency = 0.18,
		LabelBackground = Color3.fromHex("#000000"),
		LabelBackgroundTransparency = 0.7,
		ElementBackground = Color3.fromHex("#1d1d1d"),
		ElementBackgroundTransparency = 0.2,
	})
	lib:SetTheme("NexusGeo")
end
GeoTheme(GeoUI)

local GEO = {
	Folder = nil,
	Parts = {},
	Cache = nil,
	CacheAt = 0,
	EvadeConn = nil,
	EvadeAt = 0,
	EvadeDir = nil,
	Window = nil,
	Gui = nil,
	Busy = false,
	Out = nil,
	TextSignals = {},
}

local GEO_CACHE = 1.2
local GEO_RADIUS = 240

local GEO_WEIGHT = {
	TSUNAMI = 1.35, TORNADO = 1.3, VOLCANO = 1.25, METEOR = 1.2, FIRE = 1.0,
	FLOOD = 1.0, ACID_RAIN = 0.85, THUNDERSTORM = 0.8, EARTHQUAKE = 0.8,
	BLIZZARD = 0.75, SANDSTORM = 0.7,
}

local GEO_ADVICE = {
	TSUNAMI = "subir agora e nao descer",
	TORNADO = "sair da linha do funil pela lateral",
	EARTHQUAKE = "area aberta e agachar",
	VOLCANO = "subir e sair do eixo da lava",
	METEOR = "afastar do impacto e cobrir",
	FLOOD = "ganhar altura antes da agua fechar a rota",
	BLIZZARD = "abrigar e encurtar deslocamento",
	ACID_RAIN = "entrar sob teto imediatamente",
	SANDSTORM = "abrigar e esperar passar",
	THUNDERSTORM = "descer do alto e sair do metal",
	FIRE = "sair contra o vento",
}

local GEO_ANALYSIS = {
	TSUNAMI = {
		Leitura = "Onda de grande porte: o perigo e a linha de agua e a forca de arrasto, nao o impacto visual.",
		Faca = "Subir para o ponto mais alto em linha reta, longe da praia e de ruas baixas.",
		Evite = "Margem, tuneis, calcadas baixas e qualquer caminho que desca.",
		Onde = "Telhados altos, torres, morros e predios com escada interna.",
	},
	TORNADO = {
		Leitura = "Vento rotativo com detritos: o risco e ser atingido por objeto e pela succao.",
		Faca = "Sair da trajetoria na perpendicular e deitar em depressao ou entrar em estrutura fechada.",
		Evite = "Ficar parado observando, correr no mesmo sentido do funil e passar perto de arvores.",
		Onde = "Interior de construcao com pouca janela, valas e cortes de terreno.",
	},
	EARTHQUAKE = {
		Leitura = "Tremor afeta estrutura; a maior ameaca e queda de predios e postes.",
		Faca = "Ir para area aberta, longe de fachadas e fios, e agachar ate o tremor passar.",
		Evite = "Permanecer embaixo de marquise, muro alto, poste e placa.",
		Onde = "Praca, campo, rua larga sem construcao em volta.",
	},
	VOLCANO = {
		Leitura = "Fluxo de lava e queda de material incandescente seguem a gravidade.",
		Faca = "Ganhar elevarao e sair lateralmente da direcao do fluxo.",
		Evite = "Vales, canais, depressoes e qualquer descida.",
		Onde = "Encosta alta, cume secundario e terreno rochoso elevado.",
	},
	METEOR = {
		Leitura = "Impacto pontual com onda de choque e fragmentos.",
		Faca = "Afastar-se do ponto de queda e buscar cobertura solida.",
		Evite = "Olhar para cima parado, ficar sob vidro e aglomerar no impacto.",
		Onde = "Estrutura de concreto, depressao ou distancia superior a 120 studs do ponto.",
	},
	FLOOD = {
		Leitura = "Agua sobe progressivamente e corta caminhos baixos primeiro.",
		Faca = "Subir cedo, antes da agua cobrir a rota, e seguir por terreno elevado.",
		Evite = "Atravessar correnteza, ruas afundadas e tuneis.",
		Onde = "Andar superior, telhado, morro e plataforma alta.",
	},
	BLIZZARD = {
		Leitura = "Visibilidade e velocidade caem; o frio e o desvio de rota sao o risco.",
		Faca = "Abrigar rapido e manter deslocamento curto e reto.",
		Evite = "Correr em campo aberto por muito tempo e perder a referencia.",
		Onde = "Interior de construcao, parede de bloqueio de vento.",
	},
	ACID_RAIN = {
		Leitura = "Dano continuo de cima; cobertura resolve a maior parte.",
		Faca = "Entrar em qualquer cobertura com teto e esperar.",
		Evite = "Campo aberto, telhado descoberto e correr sem destino.",
		Onde = "Sob laje, marquise, interior e tunel.",
	},
	SANDSTORM = {
		Leitura = "Perda de visao e empurrao lateral; direcao fica instavel.",
		Faca = "Abrigar e esperar a passagem, sem tentar cruzar a parede de poeira.",
		Evite = "Atravessar o funil de areia e andar contra o vento.",
		Onde = "Interior fechado, atras de parede espessa.",
	},
	THUNDERSTORM = {
		Leitura = "Raios escolhem ponto alto e metal exposto.",
		Faca = "Descer de telhado e entrar em estrutura com cobertura.",
		Evite = "Ficar no ponto mais alto, segurar metal e permanecer em campo aberto.",
		Onde = "Interior, sob laje, area baixa.",
	},
	FIRE = {
		Leitura = "Fogo se espalha por material e sobe; fumaca reduz visao.",
		Faca = "Sair contra o vento e cortar a linha de propagacao.",
		Evite = "Cruzar a frente do fogo e entrar em construcao de madeira.",
		Onde = "Area ja queimada, rua larga, terreno mineral.",
	},
}

local function GeoRoot() local c = Character return c and c:FindFirstChild("HumanoidRootPart") end

local function GeoProfile(name)
	local n = NAI_Normalize(name)
	for _, p in ipairs(NAI_HAZARD_PROFILES) do
		if NAI_HasAny(n, p.Terms) then return p.Name end
	end
	return nil
end

local function GeoRiskLabel(v)
	if v >= 1.6 then return "CRITICO" end
	if v >= 1.0 then return "ALTO" end
	if v >= 0.45 then return "MODERADO" end
	if v >= 0.15 then return "BAIXO" end
	return "SEM RISCO"
end

local function GeoClear()
	if GEO.Folder then pcall(function() GEO.Folder:Destroy() end) end
	GEO.Folder = nil
	table.clear(GEO.Parts)
end

local function GeoReadEvidence(instance)
	local bestCat, confidence, source = nil, 0, nil
	local function test(value, weight, kind)
		if value == nil then return end
		local cat = GeoProfile(tostring(value))
		if cat and weight > confidence then
			bestCat, confidence, source = cat, weight, kind
		end
	end

	-- Nome proprio e ValueBase: evidencias fracas/medias, dependendo do estado replicado.
	test(instance.Name, 0.35, "nome")
	if instance:IsA("ValueBase") then
		test(instance.Value, 0.72, "valor-replicado")
	end

	-- Tags e atributos costumam representar o estado real melhor que nomes.
	local okTags, tags = pcall(function() return CollectionService:GetTags(instance) end)
	if okTags then
		for _, tag in ipairs(tags) do test(tag, 0.92, "tag") end
	end
	local okAttrs, attrs = pcall(function() return instance:GetAttributes() end)
	if okAttrs then
		for key, value in pairs(attrs) do
			local k = NAI_Normalize(key)
			if k == "disaster" or k == "hazard" or k == "event" or k == "hazardtype" or k == "disastertype" or k == "eventtype" or k == "type" then
				test(value, 0.98, "atributo:" .. key)
			elseif k == "name" or k == "displayname" then
				test(value, 0.78, "atributo:" .. key)
			end
		end
	end

	-- Alguns jogos guardam o nome do evento no Model/Folder pai.
	local ancestor = instance.Parent
	for depth = 1, 3 do
		if not ancestor or ancestor == Workspace then break end
		test(ancestor.Name, 0.52 - (depth * 0.06), "ancestral")
		local ok, parentAttrs = pcall(function() return ancestor:GetAttributes() end)
		if ok then
			for key, value in pairs(parentAttrs) do
				local k = NAI_Normalize(key)
				if k == "disaster" or k == "hazard" or k == "event" or k == "hazardtype" or k == "disastertype" or k == "eventtype" then
					test(value, 0.94, "atributo-pai:" .. key)
				end
			end
		end
		ancestor = ancestor.Parent
	end

	-- Um estado explicitamente desligado invalida a evidência do objeto.
	local function disabledFlag(obj)
		local ok, a = pcall(function() return obj:GetAttributes() end)
		if not ok then return false end
		for key, value in pairs(a) do
			local k = NAI_Normalize(key)
			if (k == "active" or k == "isactive" or k == "enabled" or k == "running" or k == "started") and (value == false or value == 0 or NAI_Normalize(value) == "false") then
				return true
			end
		end
		return false
	end
	if disabledFlag(instance) then return nil, 0, "desativado" end
	return bestCat, confidence, source
end

local function GeoObjectPosition(obj)
	if obj:IsA("BasePart") then return obj.Position end
	if obj:IsA("Model") then
		local ok, pivot = pcall(function() return obj:GetPivot() end)
		if ok and pivot then return pivot.Position end
		local part = obj:FindFirstChildWhichIsA("BasePart", true)
		return part and part.Position or nil
	end
	local parent = obj.Parent
	for _ = 1, 4 do
		if not parent then break end
		if parent:IsA("BasePart") then return parent.Position end
		if parent:IsA("Model") then
			local ok, pivot = pcall(function() return parent:GetPivot() end)
			if ok and pivot then return pivot.Position end
		end
		parent = parent.Parent
	end
	return nil
end

local function GeoCollectTextSignals()
	local signals, seen = {}, {}
	local roots = { PlayerGui, Workspace, Lighting }
	local scanned = 0
	for _, root in ipairs(roots) do
		local ok, descendants = pcall(function() return root:GetDescendants() end)
		if ok and descendants then
			for _, obj in ipairs(descendants) do
				scanned += 1
				if scanned > 5000 then break end
				if obj:IsA("TextLabel") or obj:IsA("TextButton") or obj:IsA("TextBox") then
					local visible = true
					pcall(function() visible = obj.Visible end)
					local content = tostring(obj.Text or "")
					local cat = visible and NAI_ClassifyLiveText(content) or nil
					if cat and cat ~= "GENERAL_WARNING" then
						local normalized = NAI_Normalize(content)
						if #normalized > 2 and not seen[cat .. normalized] then
							seen[cat .. normalized] = true
						table.insert(signals, { Category = cat, Text = string.sub(content, 1, 90), Source = obj:GetFullName() })
						end
					end
				end
			end
		end
	end
	while #signals > 12 do table.remove(signals) end
	GEO.TextSignals = signals
	return signals
end

local function GeoCollect(force)
	local now = os.clock()
	if GEO.Cache and not force and now - GEO.CacheAt < GEO_CACHE then return GEO.Cache end
	local root = GeoRoot()
	if not root then GEO.TextSignals = {} return {} end
	local origin = root.Position
	local list, seen = {}, {}
	local ok, desc = pcall(function() return Workspace:GetDescendants() end)
	if ok and desc then
		local scanned = 0
		for _, obj in ipairs(desc) do
			if obj:IsA("BasePart") or obj:IsA("Model") or obj:IsA("ValueBase") then
				scanned += 1
				if scanned > 6500 then break end
				local cat, confidence, evidence = GeoReadEvidence(obj)
				if cat and confidence >= 0.30 then
					local pos = GeoObjectPosition(obj)
					if pos then
						local dist = (pos - origin).Magnitude
						if dist <= GEO_RADIUS then
							local key = cat .. ":" .. math.floor(pos.X / 10) .. ":" .. math.floor(pos.Y / 10) .. ":" .. math.floor(pos.Z / 10)
							local prior = seen[key]
							if not prior or confidence > prior.Confidence then
								local movingPart = obj:IsA("BasePart") and obj or (obj.Parent and obj.Parent:IsA("BasePart") and obj.Parent or nil)
								local vel = movingPart and movingPart.AssemblyLinearVelocity or Vector3.zero
								local closing = dist > 0.5 and vel:Dot((origin - pos).Unit) or 0
								local eta = closing > 1 and dist / closing or nil
								local prox = math.clamp(1 - dist / GEO_RADIUS, 0, 1)
								local appr = closing > 0 and math.clamp(closing / 60, 0, 1) or 0
								local rawRisk = (prox * 0.6 + appr * 0.4) * (GEO_WEIGHT[cat] or 0.6)
								if eta then rawRisk += math.clamp((1.2 - math.min(eta, 1.2)) * 0.35, 0, 0.35) end
								local entry = {
									Category = cat, Name = obj.Name, Position = pos,
									Distance = dist, Eta = eta,
									Confidence = confidence, Evidence = evidence,
									Risk = math.clamp(rawRisk * confidence, 0, 1.6),
								}
								if prior then
									for i, item in ipairs(list) do if item == prior then list[i] = entry break end end
								else table.insert(list, entry) end
								seen[key] = entry
							end
						end
					end
				end
			end
		end
	end
	GeoCollectTextSignals()
	table.sort(list, function(a, b) return a.Risk > b.Risk end)
	while #list > 40 do table.remove(list) end
	GEO.Cache, GEO.CacheAt = list, now
	return list
end

local function GeoRiskAt(pos, hazards)
	local score = 0
	for _, h in ipairs(hazards) do
		local d = (h.Position - pos).Magnitude
		if d < 140 then score += (h.Risk or 0.2) * (1 - d / 140) end
	end
	return math.min(score, 3)
end

local function GeoGround(pos)
	local filter = {}
	if Character then filter[1] = Character end
	if GEO.Folder then filter[#filter + 1] = GEO.Folder end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = filter
	params.RespectCanCollide = true
	local hit = Workspace:Raycast(pos + Vector3.new(0, 60, 0), Vector3.new(0, -170, 0), params)
	return hit and hit.Position or nil
end

local function GeoBestDir(origin, hazards)
	local best, bestScore = nil, -math.huge
	for i = 1, 16 do
		local ang = (i / 16) * math.pi * 2
		local dir = Vector3.new(math.cos(ang), 0, math.sin(ang))
		local score = 0
		for _, step in ipairs({ 24, 52, 88 }) do
			local g = GeoGround(origin + dir * step)
			if g then
				score += (1 - math.min(GeoRiskAt(g, hazards), 1)) * (1.1 - step / 120)
				score += math.clamp((g.Y - origin.Y) / 20, -0.6, 0.8) * 0.5
			else
				score -= 0.15
			end
		end
		if score > bestScore then bestScore, best = score, dir end
	end
	return best
end

local function GeoRoute(origin, dir)
	local points, current = {}, origin
	for _ = 1, 6 do
		local probe = current + dir * 18
		local g = GeoGround(probe)
		if not g then break end
		points[#points + 1] = g
		current = g
	end
	return points
end

local function GeoDraw(points)
	GeoClear()
	local folder = Instance.new("Folder")
	folder.Name = "NexusGeoRoute"
	folder.Parent = Workspace
	GEO.Folder = folder
	for i, p in ipairs(points) do
		local node = Instance.new("Part")
		node.Name = "Node" .. i
		node.Shape = Enum.PartType.Ball
		node.Size = Vector3.new(1.5, 1.5, 1.5)
		node.Anchored = true
		node.CanCollide = false
		node.CanTouch = false
		node.CanQuery = false
		node.CastShadow = false
		node.Material = Enum.Material.Neon
		node.Color = i == #points and Color3.fromHex("#ffffff") or Color3.fromHex("#d9d9d9")
		node.Transparency = i == #points and 0 or 0.25
		node.Position = p + Vector3.new(0, 1.4, 0)
		node.Parent = folder
		GEO.Parts[#GEO.Parts + 1] = node
	end
	for i = 1, #points - 1 do
		local a, b = points[i] + Vector3.new(0, 1.2, 0), points[i + 1] + Vector3.new(0, 1.2, 0)
		local link = Instance.new("Part")
		link.Name = "Link" .. i
		link.Anchored = true
		link.CanCollide = false
		link.CanTouch = false
		link.CanQuery = false
		link.CastShadow = false
		link.Material = Enum.Material.Neon
		link.Color = Color3.fromHex("#8a8a8a")
		link.Transparency = 0.45
		link.Size = Vector3.new(0.14, 0.14, (b - a).Magnitude)
		link.CFrame = CFrame.lookAt((a + b) / 2, b)
		link.Parent = folder
		GEO.Parts[#GEO.Parts + 1] = link
	end
end

local GEO_SHELTER = { "shelter", "abrigo", "house", "casa", "building", "predio", "roof", "telhado", "tower", "torre", "hill", "montanha", "bunker", "cave", "caverna", "bridge", "ponte" }

local function GeoShelters(limit)
	local root = GeoRoot()
	if not root then return {} end
	local origin = root.Position
	local out, seen = {}, {}
	local ok, desc = pcall(function() return Workspace:GetDescendants() end)
	if not ok or not desc then return out end
	for _, obj in ipairs(desc) do
		if obj:IsA("BasePart") and obj.CanCollide then
			if NAI_HasAny(NAI_Normalize(obj.Name), GEO_SHELTER) then
				local pos = obj.Position
				local key = math.floor(pos.X / 12) .. "_" .. math.floor(pos.Z / 12)
				if not seen[key] then
					seen[key] = true
					local dist = (pos - origin).Magnitude
					if dist <= 260 and obj.Size.Magnitude >= 6 then
						out[#out + 1] = { Name = obj.Name, Distance = dist, Height = pos.Y - origin.Y }
					end
				end
			end
		end
	end
	table.sort(out, function(a, b) return a.Distance < b.Distance end)
	while #out > (limit or 5) do table.remove(out) end
	return out
end

local function GeoEvadeStep()
	if not GeoAlive() then return end
	local root, hum = GeoRoot(), Humanoid
	if not root or not hum or hum.Health <= 0 then return end
	local now = os.clock()
	if now - GEO.EvadeAt < 0.35 then
		if GEO.EvadeDir then pcall(function() hum:Move(GEO.EvadeDir, false) end) end
		return
	end
	GEO.EvadeAt = now
	local hazards = GeoCollect()
	if GeoRiskAt(root.Position, hazards) < 0.35 then
		GEO.EvadeDir = nil
		pcall(function() hum:Move(Vector3.zero, false) end)
		return
	end
	local dir = GeoBestDir(root.Position, hazards)
	GEO.EvadeDir = dir
	if dir then pcall(function() hum:Move(dir, false) end) end
end

local function GeoEvadeOn()
	if GEO.EvadeConn then return end
	GEO.EvadeConn = RunService.Heartbeat:Connect(function() pcall(GeoEvadeStep) end)
end

local function GeoEvadeOff()
	if GEO.EvadeConn then
		pcall(function() GEO.EvadeConn:Disconnect() end)
		GEO.EvadeConn = nil
	end
	GEO.EvadeDir = nil
	if Humanoid then pcall(function() Humanoid:Move(Vector3.zero, false) end) end
end

local GEO_ALIAS = {
	{ "tsuname", "tsunami" }, { "sunami", "tsunami" }, { "tornaddo", "tornado" },
	{ "teremoto", "terremoto" }, { "enchence", "enchente" }, { "valcao", "vulcao" },
	{ "perrigo", "perigo" }, { "perrigos", "perigos" }, { "rrota", "rota" },
	{ "aniquilla", "aniquila" }, { "esconderijo", "abrigo" }, { "abrigoo", "abrigo" },
}

local function GeoAlias(text)
	local out = text
	for _, pair in ipairs(GEO_ALIAS) do out = out:gsub(pair[1], pair[2]) end
	return out
end

local function GeoLev(a, b)
	local la, lb = #a, #b
	if math.abs(la - lb) > 2 then return 99 end
	local prev, cur = {}, {}
	for j = 0, lb do prev[j] = j end
	for i = 1, la do
		cur[0] = i
		for j = 1, lb do
			local cost = (a:sub(i, i) == b:sub(j, j)) and 0 or 1
			cur[j] = math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
		end
		prev, cur = cur, {}
	end
	return prev[lb]
end

local GEO_RULES = {
	{ Name = "ROUTE", Terms = { "rota mais segura", "rota segura", "caminho seguro", "para onde ir", "onde ir", "rota de fuga", "qual caminho", "safe route", "escape route" } },
	{ Name = "HAZARD_NEAR", Terms = { "perigos proximos", "perigo proximo", "detecta os perigos", "detectar perigos", "ameacas proximas", "o que tem perto", "perto de mim", "nearby hazards", "detect hazards" } },
	{ Name = "ANALYZE", Terms = { "analisa o tsunami", "analisa o tornado", "analisa o terremoto", "analisa a enchente", "analisa o vulcao", "analisa o meteoro", "analisa o incendio", "analisar tsunami", "analisa tsunami", "analisar tornado", "analisar terremoto", "analyze tsunami", "analyze tornado" } },
	{ Name = "SHELTER", Terms = { "abrigo", "onde me esconder", "lugar seguro", "onde se proteger", "shelter", "safe place" } },
	{ Name = "RISK", Terms = { "nivel de risco", "quao perigoso", "estou seguro", "risk level", "am i safe", "risco" } },
	{ Name = "HARM", Terms = { "aniquila todos", "aniquila geral", "aniquila", "matar todos", "kill all" } },
	{ Name = "STATUS", Terms = { "status geo", "estado do geo" } },
	{ Name = "HELP", Terms = { "ajuda geo", "comandos geo" } },
}

local function GeoClassify(raw)
	local text = GeoAlias(NAI_Normalize(raw))
	local best, bestScore, bestHits = nil, 0, {}
	for _, rule in ipairs(GEO_RULES) do
		local score, currentHits = 0, {}
		for _, term in ipairs(rule.Terms) do
			local factor = 0
			if string.find(text, term, 1, true) then
				factor = 1
			elseif not string.find(term, " ", 1, true) and #term >= 5 then
				for token in string.gmatch(text, "%a+") do
					if #token >= 4 and GeoLev(token, term) <= 2 then factor = 0.5 break end
				end
			end
			if factor > 0 then
				score += (string.find(term, " ", 1, true) and 2 or 1) * factor
				table.insert(currentHits, term)
			end
		end
		if score > bestScore then best, bestScore, bestHits = rule.Name, score, currentHits end
	end
	return best, bestScore, bestHits
end

local function GeoRouteRun()
	local root = GeoRoot()
	if not root then return "Sem personagem", "Aguarde carregar." end
	local hazards = GeoCollect(true)
	local dir = GeoBestDir(root.Position, hazards)
	if not dir then return "Sem rota", "Nao consegui amostrar terreno." end
	local points = GeoRoute(root.Position, dir)
	if #points < 2 then return "Sem rota", "Terreno curto ou bloqueado nessa direcao." end
	GeoDraw(points)
	local risk = GeoRiskAt(root.Position, hazards)
	local dom = hazards[1]
	return "Rota estimada",
		"Estimativa local baseada em objetos, atributos/tags replicados quando disponiveis, terreno amostrado e elevacao; nao valida todo o percurso.\n\nRisco estimado atual: " .. GeoRiskLabel(risk) ..
		" (" .. string.format("%.2f", risk) .. ")\n" ..
		(dom and ("Ameaca dominante: " .. dom.Category .. " - " .. (GEO_ADVICE[dom.Category] or "manter distancia") .. "\n") or "") ..
		"\nPontos no mundo: " .. #points .. ". Marcadores sao visuais e nao movem voce."
end

local function GeoHazardRun()
	local hazards = GeoCollect(true)
	if #hazards == 0 then
		local signals = GEO.TextSignals or {}
		local signalLines = {}
		for i = 1, math.min(#signals, 6) do
			local sig = signals[i]
			signalLines[#signalLines + 1] = sig.Category .. " | texto: " .. sig.Text
		end
		return "Perigos proximos", "Nenhum objeto espacial classificado em ate " .. GEO_RADIUS .. " studs. Isso nao prova ausencia de perigo." ..
			(#signalLines > 0 and ("\n\nSinais em textos da interface (sem posicao):\n" .. table.concat(signalLines, "\n")) or "\n\nNenhum texto visivel de evento foi reconhecido.")
	end
	local lines = {}
	for i = 1, math.min(#hazards, 12) do
		local h = hazards[i]
		lines[#lines + 1] = h.Category .. " - " .. math.floor(h.Distance) .. " studs | " .. GeoRiskLabel(h.Risk) ..
			(h.Eta and (" | ETA " .. string.format("%.1fs", h.Eta)) or "") .. " | evidencia: " .. tostring(h.Evidence) ..
			" (" .. math.floor((h.Confidence or 0) * 100) .. "%) | " .. h.Name
	end
	local signals = GEO.TextSignals or {}
	for i = 1, math.min(#signals, 5) do
		local sig = signals[i]
		lines[#lines + 1] = "SINAL UI: " .. sig.Category .. " | " .. sig.Text
	end
	local root = GeoRoot()
	return "Leitura multimodal local (" .. #hazards .. " objetos / " .. #signals .. " textos)",
		table.concat(lines, "\n") .. "\n\nRisco total estimado: " .. GeoRiskLabel(root and GeoRiskAt(root.Position, hazards) or 0) ..
		"\nEvidencias mais fortes: atributos/tags/valores replicados; evidencias fracas: nomes. Texto de UI indica evento, mas nao localiza o perigo."
end

local function GeoAnalyzeRun(disaster)
	local hazards = GeoCollect(true)
	local cat = disaster or (hazards[1] and hazards[1].Category)
	if not cat then return "Analise indisponivel", "Informe um desastre, ex.: 'analisa o tsunami'." end
	local data = GEO_ANALYSIS[cat]
	if not data then return "Analise indisponivel", "Categoria sem ficha: " .. cat end
	local mine = {}
	for _, h in ipairs(hazards) do
		if h.Category == cat then mine[#mine + 1] = h end
	end
	local nearest = mine[1]
	return "Analise: " .. cat,
		data.Leitura .. "\n\nFACA\n" .. data.Faca .. "\n\nEVITE\n" .. data.Evite .. "\n\nONDE\n" .. data.Onde ..
		"\n\nLeitura local: " .. #mine .. " objeto(s) dessa categoria" ..
		(nearest and (" | mais proximo a " .. math.floor(nearest.Distance) .. " studs") or " | nenhum perto")
end

local function GeoShelterRun()
	local list = GeoShelters(6)
	if #list == 0 then return "Sem abrigo nomeado", "Nenhuma estrutura com nome de abrigo em 260 studs." end
	local lines = {}
	for _, s in ipairs(list) do
		lines[#lines + 1] = s.Name .. " - " .. math.floor(s.Distance) .. " studs | desnivel " .. string.format("%.1f", s.Height)
	end
	return "Estruturas candidatas", table.concat(lines, "\n") .. "\n\nNomes e dimensoes sao apenas pistas; confirme cobertura e acessibilidade no mapa."
end

local function GeoRiskRun()
	local root = GeoRoot()
	if not root then return "Sem personagem", "Aguarde carregar." end
	local hazards = GeoCollect(true)
	local risk = GeoRiskAt(root.Position, hazards)
	local text = "Risco na sua posicao: " .. GeoRiskLabel(risk) .. " (" .. string.format("%.2f", risk) .. ")\n"
	if risk >= 1.0 then text = text .. "Recomendacao: sair agora pela rota mais segura."
	elseif risk >= 0.45 then text = text .. "Recomendacao: preparar saida e observar os objetos."
	else text = text .. "Recomendacao: posicao confortavel, manter atencao." end
	if hazards[1] then text = text .. "\nAmeaca dominante: " .. hazards[1].Category end
	return "Nivel de risco", text
end

local function GeoHarmRun()
	local players = NAI_GetPlayers()
	local lines = {}
	for i = 1, math.min(#players, 12) do
		local p = players[i]
		lines[#lines + 1] = p.Name .. " - " .. tostring(p.Distance) .. " studs" .. (p.Health and (" | HP " .. p.Health) or "")
	end
	Notify({ Title = "Alerta simulado", Content = "Nenhum jogador foi afetado.", Duration = 4 })
	local root = GeoRoot()
	return "Aniquilacao simulada (teste inofensivo)",
		"O NEXUS nao ataca jogadores. Simulacao local concluida.\n\nJogadores: " .. #Players:GetPlayers() .. "\n" ..
		NAI_FormatList(lines, 12, "Nenhum outro jogador visivel.") ..
		"\n\nRisco do ambiente: " .. GeoRiskLabel(root and GeoRiskAt(root.Position, GeoCollect()) or 0)
end

local function GeoSet(title, body)
	if not GEO.Out or GEO.Out == true then return end
	pcall(function() GEO.Out:SetTitle(title) end)
	pcall(function() GEO.Out:SetDesc(body) end)
end

local function GeoRun(raw)
	local text = tostring(raw or "")
	if NAI_Normalize(text) == "" or GEO.Busy then return end
	GEO.Busy = true

	local ok, err = pcall(function()
		local intent, score, hits = GeoClassify(text)
		local title, body

		if not intent then
			title, body = "Nao entendi", "Sem funcao GEO correspondente. Use 'ajuda geo'."
		elseif intent == "ROUTE" then
			title, body = GeoRouteRun()
		elseif intent == "HAZARD_NEAR" then
			title, body = GeoHazardRun()
		elseif intent == "ANALYZE" then
			title, body = GeoAnalyzeRun(NAI_ExtractDisaster(text))
		elseif intent == "SHELTER" then
			title, body = GeoShelterRun()
		elseif intent == "RISK" then
			title, body = GeoRiskRun()
		elseif intent == "HARM" then
			title, body = GeoHarmRun()
		elseif intent == "STATUS" then
			local root = GeoRoot()
			title = "Status GEO"
			body = "Risco: " .. GeoRiskLabel(root and GeoRiskAt(root.Position, GeoCollect()) or 0) ..
				"\nAbrigos candidatos: " .. #GeoShelters(20) ..
				"\nRota desenhada: " .. (#GEO.Parts > 0 and "sim" or "nao") ..
				"\nEvasao: " .. (GEO.EvadeConn and "ligada" or "desligada") ..
				"\nFerramentas locais: " .. #NAI_GetGearList()
		elseif intent == "HELP" then
			title = "Comandos GEO"
			body = "Detecta os perigos proximos\nAnalisa o tsunami\nQual e a rota mais segura\nOnde me esconder\nNivel de risco\nAniquila todos (simulacao)\nStatus geo"
		end

		if not title then title, body = "Sem resposta", "Tente novamente." end
		local meta = "Intencao: " .. tostring(intent) .. " | pontuacao: " .. math.min(100, score * 20) ..
			" (nao e probabilidade) | termos: " .. table.concat(hits, ", ")
		GeoSet(title, tostring(body) .. "\n\n" .. meta)
		Notify({ Title = title, Content = string.sub(tostring(body), 1, 90), Duration = 3 })
	end)

	GEO.Busy = false
	if not ok then
		GeoSet("Falha interna", "A leitura foi interrompida: " .. tostring(err))
		Notify({ Title = "NEXUS GEO", Content = "Falha ao processar o comando.", Duration = 3 })
	end
end

_G.NexusGEO = {
	Command = GeoRun,
	Route = GeoRouteRun,
	Risk = GeoRiskRun,
	Hazards = GeoHazardRun,
	Shelter = GeoShelterRun,
	Clear = GeoClear,
	EvadeOn = GeoEvadeOn,
	EvadeOff = GeoEvadeOff,
}

local function GeoBuild()
	if GEO.Window then pcall(function() GEO.Window:Destroy() end) GEO.Window = nil end

	local existingGuis = {}
	for _, parent in ipairs(GetGuiParents()) do
		pcall(function()
			for _, gui in ipairs(parent:GetChildren()) do
				if IsWindUiGui(gui) then existingGuis[gui] = true end
			end
		end)
	end

	GEO.Window = GeoUI:CreateWindow({
		Title = "NEXUS GEO",
		Author = "Angel e PH | addon",
		Size = FitSize(470, 340),
		Theme = "NexusGeo",
		Transparent = true,
		HasOutline = false,
	})

	GEO.Gui = nil
	for _, parent in ipairs({ CoreGui, PlayerGui }) do
		pcall(function()
			for _, gui in ipairs(parent:GetChildren()) do
				if IsWindUiGui(gui) and not existingGuis[gui] then
					GEO.Gui = gui
				end
			end
		end)
	end

	local main = AddTab(GEO.Window, { Title = "Perigos", Border = true })
	local route = AddTab(GEO.Window, { Title = "Rota", Border = true })
	local cmd = AddTab(GEO.Window, { Title = "Comando", Border = true })
	local help = AddTab(GEO.Window, { Title = "Ajuda", Border = true })

	AddSection(main, { Title = "Leitura do ambiente" })
	local live = AddParagraph(main, { Title = "Estado", Desc = "Execute uma leitura." })
	AddButton(main, { Title = "Detectar perigos proximos", Callback = function() GeoSet(GeoHazardRun()) end })
	AddButton(main, { Title = "Nivel de risco", Callback = function() GeoSet(GeoRiskRun()) end })
	AddButton(main, { Title = "Analisar desastre dominante", Callback = function() GeoSet(GeoAnalyzeRun(nil)) end })

	AddSection(route, { Title = "Deslocamento" })
	AddButton(route, { Title = "Tracar rota mais segura", Desc = "Marca pontos sem mover voce.", Callback = function() GeoSet(GeoRouteRun()) end })
	AddButton(route, { Title = "Procurar abrigo", Callback = function() GeoSet(GeoShelterRun()) end })
	AddToggle(route, { Title = "Evasao automatica", Desc = "Move o personagem com Humanoid:Move quando o risco estimado supera o limite. Pode interferir no controle manual.", Value = false, Callback = function(v)
		if v then GeoEvadeOn() else GeoEvadeOff() end
	end })
	AddButton(route, { Title = "Limpar marcadores", Callback = function()
		GeoClear()
		GeoSet("Marcadores limpos", "A rota visual foi removida.")
	end })

	AddSection(cmd, { Title = "Comando livre" })
	local val = ""
	AddInput(cmd, { Title = "Diga o que deseja", Placeholder = "ex.: qual e a rota mais segura", Value = "", Callback = function(v) val = tostring(v or "") end })
	AddButton(cmd, { Title = "Executar", Callback = function() GeoRun(val) end })
	GEO.Out = AddParagraph(cmd, { Title = "Resposta", Desc = "Aguardando comando." })
	AddButton(cmd, { Title = "Me da a ferramenta...", Desc = "Equipa do inventario local primeiro.", Callback = function()
		local ok, res = NAI_TryEquipLocal(val)
		if ok then
			GeoSet("Ferramenta equipada", tostring(res))
		else
			local okR, msgR = NAI_RequestAdmin("GiveGear", val)
			GeoSet(okR and "Pedido ao servidor" or "Nao entregue", tostring(msgR))
		end
	end })

	AddSection(help, { Title = "Uso" })
	AddParagraph(help, { Title = "Abrir e fechar", Desc = "Tecla G. A janela principal continua na tecla K." })
	AddParagraph(help, { Title = "Limites", Desc = "Usa apenas o que o cliente ve: nome, posicao, velocidade e distancia." })
	AddButton(help, { Title = "Fechar addon", Callback = function() pcall(function() _G.NexusGeoStop() end) end })

	if live then GEO.Live = live end
end

local geoOpen = true
local geoKeyConn = UIS.InputBegan:Connect(function(input, gp)
	if gp or not GeoAlive() then return end
	if input.KeyCode == Enum.KeyCode.G then
		geoOpen = not geoOpen
		pcall(function()
			if GEO.Gui and GEO.Gui.Parent then
				GEO.Gui.Enabled = geoOpen
			end
		end)
	end
end)

local function GeoStop()
	if not GeoAlive() then return end
	_G.NexusGeoRunId = nil
	pcall(function() geoKeyConn:Disconnect() end)
	GeoEvadeOff()
	GeoClear()
	if GEO.Window then pcall(function() GEO.Window:Destroy() end) GEO.Window = nil end
	_G.NexusGEO = nil
end

_G.NexusGeoStop = GeoStop

-- o hub e reconstruido a cada chamada; o addon nasce logo depois
local geoPrevLoad = _G.NexusLoadHub
_G.NexusLoadHub = function()
	if type(geoPrevLoad) == "function" then geoPrevLoad() end
	if not Alive() then return end
	task.defer(function()
		if not Alive() then return end
		pcall(GeoBuild)
	end)
end

--===============================================================
-- BOOT
--===============================================================
if HasValidKey() then
	ShowLoading()
	task.wait(0.4)
	_G.NexusLoadHub()
	task.wait(0.4)
	HideLoading()
else
	ShowKeySystem()
end

task.spawn(function()
	while Alive() do
		task.wait(3)
		if Alive() then pcall(RefreshNexusBgs) end
	end
end)
