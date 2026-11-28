package com.smeshariki.gameplay.client;

import com.smeshariki.gameplay.lava.LavaWaveEntity;
import com.smeshariki.gameplay.lava.LavaWaves;

import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestServerContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.SnowLayerBlock;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Волны воды, снега и лавы по рельефу. Строки WAVE в лог.
 * A — вода: верхний пруд y=200 (x 0..15), порог x=16, нижний пруд y=197 (x 17..40): волна должна спуститься на 3 блока.
 * B — лавина вниз по склону: снежные блоки, на 1 ниже каждые 3 блока по x.
 * C — лавина вверх: на 1 выше каждые 2 блока по z.
 * D — контроль: лава ровная, как раньше (подъём слоя после обрушения).
 * У каждого вида свинья на пути и свинья-контроль сбоку вне ширины.
 */
public class WaveTest implements FabricClientGameTest {
	static void log(String s) {
		System.out.println("WAVE " + s);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		try {
			run(context);
		} catch (Throwable t) {
			log("EXCEPTION " + t);
			t.printStackTrace(System.out);
		}
		log("DONE");
	}

	static int snowA(int x) {
		return 205 - x / 3;
	}

	static int snowUp(int z) {
		return 195 + (z - 60) / 2;
	}

	/** Только снимки лавины сбоку на склоне из слоёв снега на камне (жалоба «части волны серые»). */
	static final boolean ONLY_SHOTS = true;

	void run(ClientGameTestContext context) {
		if (ONLY_SHOTS) {
			shots(context);
			return;
		}
		try (TestSingleplayerContext w = context.worldBuilder().adjustSettings(st -> st.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE)).create()) {
			TestServerContext server = w.getServer();
			context.waitTicks(40);
			server.runCommand("gamemode creative @a");
			server.runCommand("gamerule doDaylightCycle false");
			server.runCommand("time set noon");
			server.runCommand("tp @a 20 215 0");
			context.waitTicks(40);

			// A: вода
			server.runCommand("fill -1 192 -5 41 206 5 stone");
			server.runCommand("fill 0 201 -3 40 206 3 air");
			server.runCommand("fill 0 199 -3 15 200 3 water");
			server.runCommand("fill 17 198 -3 40 200 3 air");
			server.runCommand("fill 17 196 -3 40 197 3 water");
			// B: лавина вниз
			server.runCommand("fill -1 188 26 37 215 34 air");
			for (int x = 0; x <= 36; x++) {
				server.runCommand("fill " + x + " 188 27 " + x + " " + (snowA(x) - 1) + " 33 stone");
				server.runCommand("fill " + x + " " + snowA(x) + " 27 " + x + " " + snowA(x) + " 33 snow_block");
			}
			// C: лавина вверх
			server.runCommand("fill 0 190 58 7 220 90 air");
			for (int z = 60; z <= 90; z++) {
				server.runCommand("fill 1 190 " + z + " 6 " + (snowUp(z) - 1) + " " + z + " stone");
				server.runCommand("fill 1 " + snowUp(z) + " " + z + " 6 " + snowUp(z) + " " + z + " snow_block");
			}
			// D: лава
			server.runCommand("fill -1 196 -42 21 206 -32 stone");
			server.runCommand("fill 0 201 -40 20 206 -34 air");
			server.runCommand("fill 0 199 -40 20 200 -34 lava");
			context.waitTicks(20);

			String common = ",Speed:8f,Height:3f,HalfWidth:1.5f";
			server.runCommand("summon gameplaymod:lava_wave 0.5 201 0.5 {Group:\"a\",Yaw:-90f,Length:34f,Rise:1,PeakY:203" + common + "}");
			server.runCommand("summon gameplaymod:lava_wave 0.5 " + (snowA(0) + 1) + " 30.5 {Group:\"b\",Yaw:-90f,Length:30f,Rise:2" + common + "}");
			server.runCommand("summon gameplaymod:lava_wave 3.5 " + (snowUp(60) + 1) + " 60.5 {Group:\"c\",Yaw:0f,Length:24f,Rise:1,Speed:8f,Height:3f,HalfWidth:2f}");
			server.runCommand("summon gameplaymod:lava_wave 0.5 201 -36.5 {Group:\"d\",Yaw:-90f,Length:16f,Rise:1,PeakY:204" + common + "}");
			// свиньи: на пути и контроль вне ширины
			server.runCommand("summon pig 25.5 198 0.5 {active_effects:[{id:\"minecraft:slowness\",amplifier:20,duration:100000,show_particles:0b}]}");
			server.runCommand("summon pig 25.5 198 4.5 {active_effects:[{id:\"minecraft:slowness\",amplifier:20,duration:100000,show_particles:0b}]}");
			server.runCommand("summon pig 12.5 " + (snowA(12) + 1) + " 30.5 {active_effects:[{id:\"minecraft:slowness\",amplifier:20,duration:100000,show_particles:0b}]}");
			server.runCommand("summon pig 12.5 " + (snowA(12) + 1) + " 33.5 {active_effects:[{id:\"minecraft:slowness\",amplifier:20,duration:100000,show_particles:0b}]}");
			context.waitTicks(20);

			water(context, server);
			snowDown(context, server);
			snowUp(context, server);
			lava(context, server);
		}
	}

	void shots(ClientGameTestContext context) {
		try (TestSingleplayerContext w = context.worldBuilder().adjustSettings(st -> st.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE)).create()) {
			TestServerContext server = w.getServer();
			context.waitTicks(40);
			server.runCommand("gamemode creative @a");
			server.runCommand("gamerule doDaylightCycle false");
			server.runCommand("time set noon");
			server.runCommand("fill -2 185 20 40 220 40 air");
			// склон: камень, сверху слой снега; ступень 1 блок каждые 3 блока по x, поперёк — ступень 1 блок каждые 4 по z
			for (int x = 0; x <= 36; x++) {
				for (int z = 24; z <= 36; z += 4) {
					int g = snowA(x) + (z - 24) / 4;
					server.runCommand("fill " + x + " 185 " + z + " " + x + " " + (g - 1) + " " + (z + 3) + " stone");
					server.runCommand("fill " + x + " " + g + " " + z + " " + x + " " + g + " " + (z + 3) + " snow[layers=1]");
				}
			}
			context.waitTicks(10);
			server.runCommand("summon gameplaymod:lava_wave 0.5 " + (snowA(0) + 1 + 1) + " 30.5 {Group:\"s\",Yaw:-90f,Length:30f,Rise:0,Speed:4f,Height:3f,HalfWidth:6f}");
			server.runCommand("fill 13 213 7 15 213 9 glass");
			server.runCommand("tp @a 14.5 214 8.5 15 35");
			server.runCommand("effect give @a night_vision 1000 0 true");
			context.waitTicks(100);
			context.takeScreenshot("snow_before");
			server.runOnServer(sv -> log("s: запущено у " + LavaWaves.launch(sv, "s")));
			for (int i = 1; i <= 6; i++) {
				context.waitTicks(20);
				log("s " + profile(context, server, "s", new int[] { 3, 9, 15, 21, 27 }));
				context.takeScreenshot("snow_side_" + i);
			}
		}
	}

	static LavaWaveEntity wave(MinecraftServer sv, String group) {
		for (Entity e : sv.overworld().getAllEntities()) if (e instanceof LavaWaveEntity w && group.equals(w.group())) return w;
		return null;
	}

	static String pigs(MinecraftServer sv, double minX, double maxX, double minZ, double maxZ) {
		StringBuilder b = new StringBuilder();
		for (Entity e : sv.overworld().getAllEntities()) {
			if (!(e instanceof net.minecraft.world.entity.animal.pig.Pig p)) continue;
			if (p.getX() < minX || p.getX() > maxX || p.getZ() < minZ || p.getZ() > maxZ) continue;
			b.append(String.format(java.util.Locale.ROOT, " [%.2f %.2f %.2f hp %.1f]", p.getX(), p.getY(), p.getZ(), p.getHealth()));
		}
		return b.toString();
	}

	/** Верх волны по средней линии в точках пути, у сервера и у клиента. */
	static String profile(ClientGameTestContext context, TestServerContext server, String group, int[] along) {
		return server.computeOnServer(sv -> {
			LavaWaveEntity w = wave(sv, group);
			if (w == null) return "нет маркера";
			double t = w.waveTime(0);
			StringBuilder b = new StringBuilder(String.format(java.util.Locale.ROOT, "kind=%s t=%.0f crest=%.1f", w.kind(), t, w.crest(t)));
			var c = w.course();
			for (int a : along) {
				double x = w.getX() + c.x * a, z = w.getZ() + c.z * a;
				var col = w.column((int) Math.floor(x), (int) Math.floor(z));
				b.append(String.format(java.util.Locale.ROOT, " | %d: пов %.2f верх %.2f", a, col.surface(), w.topAt(x, z, t)));
			}
			return b.toString();
		});
	}

	static String clientProfile(ClientGameTestContext context, String group, int[] along) {
		return context.computeOnClient(mc -> {
			for (Entity e : mc.level.entitiesForRendering()) {
				if (!(e instanceof LavaWaveEntity w) || !group.equals(groupOf(w))) continue;
				double t = w.waveTime(0);
				StringBuilder b = new StringBuilder(String.format(java.util.Locale.ROOT, "клиент kind=%s t=%.0f", w.kind(), t));
				var c = w.course();
				for (int a : along) {
					double x = w.getX() + c.x * a, z = w.getZ() + c.z * a;
					b.append(String.format(java.util.Locale.ROOT, " | %d: пов %.2f верх %.2f", a, w.column((int) Math.floor(x), (int) Math.floor(z)).surface(), w.topAt(x, z, t)));
				}
				return b.toString();
			}
			return "клиент: маркеров нет";
		});
	}

	/** Группа у клиента не синхронизируется: ищем по месту. */
	static String groupOf(LavaWaveEntity w) {
		if (Math.abs(w.getZ() - 0.5) < 1) return "a";
		if (Math.abs(w.getZ() - 30.5) < 1) return "b";
		if (w.getZ() > 59) return "c";
		return "d";
	}

	/** Пустить волну и следить, пока гребень на {@code along}; в {@code shotAt} — снимок. */
	static void follow(ClientGameTestContext context, TestServerContext server, String group, int[] along, int ticks, String shot, int shotAt) {
		server.runOnServer(sv -> log(group + ": запущено у " + LavaWaves.launch(sv, group)));
		for (int i = 0; i <= ticks; i += 10) {
			context.waitTicks(10);
			log(group + " " + profile(context, server, group, along));
			if (i == 40) log(group + " " + clientProfile(context, group, along));
			if (shot != null && i == shotAt) context.takeScreenshot(shot);
		}
	}

	void water(ClientGameTestContext context, TestServerContext server) {
		server.runCommand("tp @a 30 205 -10 -30 25");
		context.waitTicks(40);
		log("A до:" + server.computeOnServer(sv -> pigs(sv, 0, 41, -5, 5)));
		follow(context, server, "a", new int[] { 4, 12, 18, 25, 32 }, 110, "water_wave", 50);
		log("A после:" + server.computeOnServer(sv -> pigs(sv, 0, 60, -5, 5)));
		context.waitTicks(60);
		log("A вода после подъёма: верх у маркера " + server.computeOnServer(sv -> top(sv.overworld(), 0, 0, Blocks.WATER)) + " (было 200), нижний пруд " + server.computeOnServer(sv -> top(sv.overworld(), 25, 0, Blocks.WATER)));
	}

	void snowDown(ClientGameTestContext context, TestServerContext server) {
		server.runCommand("tp @a 18 212 20 0 30");
		context.waitTicks(40);
		log("B до:" + server.computeOnServer(sv -> pigs(sv, 0, 40, 26, 34)));
		follow(context, server, "b", new int[] { 3, 9, 15, 21, 27 }, 110, "snow_down", 50);
		log("B после:" + server.computeOnServer(sv -> pigs(sv, 0, 60, 26, 34)));
		context.waitTicks(80);
		server.runOnServer(sv -> {
			StringBuilder b = new StringBuilder("B снег после обрушения по x (у z=30):");
			for (int x = 20; x <= 36; x += 2) b.append(" ").append(x).append(":").append(snowAt(sv.overworld(), x, snowA(x) + 1, 30));
			log(b.toString());
		});
	}

	void snowUp(ClientGameTestContext context, TestServerContext server) {
		server.runCommand("tp @a 12 215 72 90 30");
		context.waitTicks(40);
		server.runCommand("tp @a 3.5 " + (snowUp(70) + 1) + " 70.5 0 20");
		context.waitTicks(30);
		String before = context.computeOnClient(mc -> String.format(java.util.Locale.ROOT, "%.2f %.2f %.2f", mc.player.getX(), mc.player.getY(), mc.player.getZ()));
		follow(context, server, "c", new int[] { 2, 8, 14, 20 }, 80, "snow_up", 30);
		log("C игрок (клиент) до " + before + " после " + context.computeOnClient(mc -> String.format(java.util.Locale.ROOT, "%.2f %.2f %.2f летит %s", mc.player.getX(), mc.player.getY(), mc.player.getZ(), mc.player.getAbilities().flying)));
	}

	void lava(ClientGameTestContext context, TestServerContext server) {
		server.runCommand("tp @a 10 210 -50 0 30");
		context.waitTicks(40);
		follow(context, server, "d", new int[] { 4, 10, 15 }, 60, "lava_wave", 20);
		context.waitTicks(60);
		log("D лава после: верх " + server.computeOnServer(sv -> top(sv.overworld(), 5, -37, Blocks.LAVA)) + " (было 200)");
	}

	static int top(ServerLevel level, int x, int z, net.minecraft.world.level.block.Block block) {
		for (int y = 215; y > 180; y--) if (level.getBlockState(new BlockPos(x, y, z)).is(block)) return y;
		return Integer.MIN_VALUE;
	}

	static String snowAt(ServerLevel level, int x, int y, int z) {
		BlockState s = level.getBlockState(new BlockPos(x, y, z));
		return s.is(Blocks.SNOW) ? "слой" + s.getValue(SnowLayerBlock.LAYERS) : s.isAir() ? "воздух" : s.getBlock().getName().getString();
	}
}
