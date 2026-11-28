package com.smeshariki.gameplay.client;

import java.util.List;
import java.util.Locale;

import com.smeshariki.gameplay.cloth.ClothEntity;
import com.smeshariki.gameplay.cloth.Cloths;
import com.smeshariki.gameplay.rope.RopeEntity;
import com.smeshariki.gameplay.rope.RopeItem;
import com.smeshariki.gameplay.rope.Ropes;
import com.smeshariki.gameplay.wind.WindMarkerEntity;
import com.smeshariki.gameplay.wind.Winds;

import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestServerContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/**
 * Ткань из ширм. Строки CLOTH в лог.
 * A (z=0) — полотнище 4×3 под каменной балкой, маркер ветра поперёк плоскости; B (z=30) — такое же без ветра (контроль).
 * Нижний ряд узлов: средние x, y, z у сервера и клиента. Потом верёвка на нижний средний узел A, разборка обоих.
 */
public class ClothTest implements FabricClientGameTest {
	static void log(String s) {
		System.out.println("CLOTH " + s);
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

	static void build(TestServerContext server, int z) {
		server.runCommand("fill -2 200 " + (z - 3) + " 8 214 " + (z + 3) + " air");
		server.runCommand("fill 0 210 " + z + " 5 210 " + z + " stone");
		server.runCommand("fill 1 207 " + z + " 4 209 " + z + " buildmod:painted_screen[facing=north,r=7,g=0,b=0]");
	}

	static ClothEntity cloth(Level level, int z) {
		List<ClothEntity> list = level.getEntitiesOfClass(ClothEntity.class, new AABB(-5, 195, z - 8, 10, 215, z + 8));
		return list.isEmpty() ? null : list.get(0);
	}

	/** Средний нижний ряд узлов: x, y, z и наибольшее отклонение по z от плоскости. */
	static String bottom(ClothEntity c) {
		if (c == null) return "нет ткани";
		int j = c.ny() - 1;
		double[] p = new double[3];
		double sx = 0, sy = 0, sz = 0, maxDz = 0;
		for (int i = 0; i < c.nx(); i++) {
			c.node(i, j, 1f, p);
			sx += p[0];
			sy += p[1];
			sz += p[2];
			maxDz = Math.max(maxDz, Math.abs(p[2]));
		}
		int n = c.nx();
		Vec3 b = c.position();
		return String.format(Locale.ROOT, "низ x %.2f y %.2f z %.2f, |dz|max %.2f (узлов %d×%d)", b.x + sx / n, b.y + sy / n, b.z + sz / n, maxDz, c.nx(), c.ny());
	}

	static String both(ClientGameTestContext context, TestServerContext server, int z) {
		String s = server.computeOnServer(sv -> bottom(cloth(sv.overworld(), z)));
		String c = context.computeOnClient(mc -> bottom(cloth(mc.level, z)));
		return "сервер [" + s + "] клиент [" + c + "]";
	}

	/** Только опора: C — без балки (падает на пол y=200), D — балку ломают после сборки, E — без балки, но на верёвке длиной 4 к блоку. */
	static final boolean ONLY_SUPPORT = true;

	/** Средняя высота верхнего и нижнего ряда узлов. */
	static String rows(ClothEntity c) {
		if (c == null) return "нет ткани";
		double[] p = new double[3];
		double top = 0, bot = 0;
		for (int i = 0; i < c.nx(); i++) {
			c.node(i, 0, 1f, p);
			top += p[1];
			c.node(i, c.ny() - 1, 1f, p);
			bot += p[1];
		}
		return String.format(Locale.ROOT, "верх y %.2f низ y %.2f держится %s", c.getY() + top / c.nx(), c.getY() + bot / c.nx(), c.supported());
	}

	static String rowsBoth(ClientGameTestContext context, TestServerContext server, int z) {
		return "сервер [" + server.computeOnServer(sv -> rows(cloth(sv.overworld(), z))) + "] клиент [" + context.computeOnClient(mc -> rows(cloth(mc.level, z))) + "]";
	}

	void support(ClientGameTestContext context) {
		try (TestSingleplayerContext w = context.worldBuilder().adjustSettings(st -> st.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE)).create()) {
			TestServerContext server = w.getServer();
			context.waitTicks(40);
			server.runCommand("gamemode creative @a");
			server.runCommand("time set noon");
			server.runCommand("fill 8 206 60 10 206 120 glass");
			server.runCommand("tp @a 9 207 90 90 0");
			context.waitTicks(40);
			for (int z : new int[] {60, 90, 120}) {
				build(server, z);
				server.runCommand("fill -2 199 " + (z - 3) + " 8 199 " + (z + 3) + " stone");
			}
			server.runCommand("fill 0 210 60 5 210 60 air");
			server.runCommand("fill 0 210 120 5 210 120 air");
			server.runCommand("setblock 3 213 120 stone");
			context.waitTicks(10);
			server.runOnServer(sv -> {
				ServerLevel level = sv.overworld();
				ServerPlayer player = sv.getPlayerList().getPlayers().get(0);
				for (int z : new int[] {60, 90, 120}) log("сборка z=" + z + " " + Cloths.assemble(player, level, new BlockPos(2, 208, z)));
				ClothEntity e = cloth(level, 120);
				double[] p = new double[3];
				e.node(e.nx() / 2, 0, 1f, p);
				RopeEntity rope = ((RopeItem) Ropes.ITEM).create(level);
				rope.setupAnchor(e, e.position().add(p[0], p[1], p[2]), player);
				level.addFreshEntity(rope);
				rope.adjustLength(-4);
				log("E верёвка длина " + rope.length() + " зацеплена " + rope.attachTo(new BlockPos(3, 213, 120), new Vec3(3.5, 213, 120.5)));
			});
			for (int i = 1; i <= 3; i++) {
				context.waitTicks(20);
				for (int z : new int[] {60, 90, 120}) log("t" + (i * 20) + " z=" + z + " " + rowsBoth(context, server, z));
			}
			server.runCommand("fill 0 210 90 5 210 90 air");
			log("D: балка сломана");
			for (int i = 1; i <= 3; i++) {
				context.waitTicks(20);
				log("D t+" + (i * 20) + " " + rowsBoth(context, server, 90));
			}
			server.runCommand("fill 8 203 84 10 203 86 glass");
			server.runCommand("tp @a 9 204 85 45 30");
			context.waitTicks(10);
			context.takeScreenshot("cloth_fallen");
			server.runCommand("fill 8 206 114 10 206 116 glass");
			server.runCommand("tp @a 9.5 207 113.5 60 -5");
			context.waitTicks(10);
			context.takeScreenshot("cloth_tethered");
			server.runOnServer(sv -> {
				ServerLevel level = sv.overworld();
				cloth(level, 60).dismantle(level);
			});
			context.waitTicks(5);
			server.runOnServer(sv -> log("C после разборки упавшей: ширм в мире " + count(sv.overworld(), 60) + ", предметов " + sv.overworld().getEntitiesOfClass(ItemEntity.class, new AABB(-10, 190, 50, 10, 220, 70)).stream().mapToInt(e -> e.getItem().getCount()).sum()));
		}
	}

	static int count(ServerLevel level, int z) {
		int n = 0;
		for (int x = -2; x <= 8; x++) for (int y = 199; y <= 212; y++) for (int dz = -3; dz <= 3; dz++) if (level.getBlockState(new BlockPos(x, y, z + dz)).is(Cloths.CLOTH)) n++;
		return n;
	}

	void run(ClientGameTestContext context) {
		if (ONLY_SUPPORT) {
			support(context);
			return;
		}
		try (TestSingleplayerContext w = context.worldBuilder().adjustSettings(st -> st.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE)).create()) {
			TestServerContext server = w.getServer();
			context.waitTicks(40);
			server.runCommand("gamemode creative @a");
			server.runCommand("gamerule doDaylightCycle false");
			server.runCommand("time set noon");
			server.runCommand("fill 1 206 -7 4 206 -5 glass");
			server.runCommand("fill 8 206 1 10 206 3 glass");
			server.runCommand("tp @a 2.5 207 -6 0 0");
			context.waitTicks(40);
			build(server, 0);
			build(server, 30);
			context.waitTicks(10);
			server.runOnServer(sv -> {
				ServerPlayer player = sv.getPlayerList().getPlayers().get(0);
				log("сборка A " + Cloths.assemble(player, sv.overworld(), new BlockPos(2, 208, 0)));
				log("сборка B " + Cloths.assemble(player, sv.overworld(), new BlockPos(2, 208, 30)));
				log("блоки после сборки: " + sv.overworld().getBlockState(new BlockPos(2, 208, 0)));
			});
			context.waitTicks(60);
			log("покой A " + both(context, server, 0));
			log("покой B " + both(context, server, 30));
			context.takeScreenshot("cloth_still");

			// ветер поперёк плоскости (вдоль +z): маркер у середины полотнища
			server.runOnServer(sv -> {
				WindMarkerEntity m = new WindMarkerEntity(Winds.TYPE, sv.overworld());
				m.setPos(2.5, 207.5, -1.5);
				m.setYaw(0);
				sv.overworld().addFreshEntity(m);
				log("ветер: направление " + m.direction() + ", у ткани " + Winds.at(sv.overworld(), new AABB(new BlockPos(2, 208, 0))));
			});
			for (int i = 1; i <= 4; i++) {
				context.waitTicks(20);
				server.runOnServer(sv -> {
					ClothEntity c = cloth(sv.overworld(), 0);
					log("отладка: ящик " + c.getBoundingBox() + " маркеров рядом " + Winds.near(sv.overworld(), c.getBoundingBox()).size() + " тик " + c.tickCount + " игрок рядом " + rf(c, "playerNear") + " ветер клетки 1,2 " + Winds.at(Winds.near(sv.overworld(), c.getBoundingBox()), sv.overworld(), new AABB(c.cellPos(1, 2))) + " клетка " + c.cellPos(1, 2) + " поз " + c.position());
				});
				log("ветер " + i + " с A " + both(context, server, 0));
			}
			log("ветер B (контроль) " + both(context, server, 30));
			server.runCommand("tp @a 9 207 2 90 0");
			context.waitTicks(10);
			context.takeScreenshot("cloth_wind_side");

			// верёвка на нижний средний узел A
			server.runOnServer(sv -> {
				ServerPlayer player = sv.getPlayerList().getPlayers().get(0);
				ClothEntity c = cloth(sv.overworld(), 0);
				double[] p = new double[3];
				c.node(c.nx() / 2, c.ny() - 1, 1f, p);
				Vec3 node = c.position().add(p[0], p[1], p[2]);
				RopeEntity rope = ((RopeItem) Ropes.ITEM).create(sv.overworld());
				rope.setupAnchor(c, node, player);
				sv.overworld().addFreshEntity(rope);
				rope.release();
				log("верёвка: узел " + fmt(node) + " крепление " + fmt(rope.anchor()));
			});
			for (int i = 1; i <= 3; i++) {
				context.waitTicks(15);
				server.runOnServer(sv -> {
					ClothEntity c = cloth(sv.overworld(), 0);
					double[] p = new double[3];
					c.node(c.nx() / 2, c.ny() - 1, 1f, p);
					RopeEntity r = sv.overworld().getEntitiesOfClass(RopeEntity.class, new AABB(-5, 190, -10, 10, 215, 10)).get(0);
					log("сервер: узел " + fmt(c.position().add(p[0], p[1], p[2])) + " крепление " + fmt(r.anchor()) + " конец " + fmt(r.position()));
				});
				log("клиент: " + context.computeOnClient(mc -> {
					ClothEntity c = cloth(mc.level, 0);
					double[] p = new double[3];
					c.node(c.nx() / 2, c.ny() - 1, 1f, p);
					List<RopeEntity> rs = mc.level.getEntitiesOfClass(RopeEntity.class, new AABB(-5, 190, -10, 10, 215, 10));
					return "узел " + fmt(c.position().add(p[0], p[1], p[2])) + " крепление " + (rs.isEmpty() ? "нет верёвки" : fmt(rs.get(0).anchor()));
				}));
			}
			context.takeScreenshot("cloth_rope");

			// разборка
			server.runOnServer(sv -> {
				ServerLevel level = sv.overworld();
				cloth(level, 0).dismantle(level);
				cloth(level, 30).dismantle(level);
			});
			context.waitTicks(15);
			server.runOnServer(sv -> {
				ServerLevel level = sv.overworld();
				int screens = 0;
				for (int x = 1; x <= 4; x++) for (int y = 207; y <= 209; y++) for (int z : new int[] {0, 30}) if (level.getBlockState(new BlockPos(x, y, z)).getBlock() != net.minecraft.world.level.block.Blocks.AIR) screens++;
				log("после разборки: ширм на местах " + screens + " из 24, " + level.getBlockState(new BlockPos(2, 208, 0)) + "; тканей " + level.getEntitiesOfClass(ClothEntity.class, new AABB(-10, 190, -10, 10, 220, 40)).size()
						+ ", верёвок " + level.getEntitiesOfClass(RopeEntity.class, new AABB(-10, 190, -10, 10, 220, 40)).size() + ", предметов на земле "
						+ level.getEntitiesOfClass(ItemEntity.class, new AABB(-10, 190, -10, 10, 220, 40)).stream().map(e -> e.getItem().toString()).toList());
			});
		}
	}

	static Object rf(Object o, String m) {
		try {
			var f = o.getClass().getDeclaredMethod(m);
			f.setAccessible(true);
			return f.invoke(o);
		} catch (Exception e) {
			return e.toString();
		}
	}

	static String fmt(Vec3 v) {
		return String.format(Locale.ROOT, "(%.2f %.2f %.2f)", v.x, v.y, v.z);
	}

	@SuppressWarnings("unused")
	private static MinecraftServer unused;
}
