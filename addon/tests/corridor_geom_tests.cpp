#include "../Src/BimGeometry.hpp"

#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

using BimGeometry::ComputePolygonClearWidthM;
using BimGeometry::Point2D;

static bool Approx(double a, double b, double eps = 1e-3)
{
    return std::abs(a - b) <= eps;
}

int main()
{
    // 1. Straight axis-aligned corridor: 8.0m x 1.25m -> 1.25m
    {
        std::vector<Point2D> rect = { {0, 0}, {8, 0}, {8, 1.25}, {0, 1.25} };
        double w = ComputePolygonClearWidthM(rect);
        assert(Approx(w, 1.25));
    }

    // 2. 45-degree rotated corridor: 10.0m x 1.0m -> 1.0m (not bounding box ~7.77m)
    {
        const double c = std::cos(3.14159265358979323846 / 4.0);
        const double s = std::sin(3.14159265358979323846 / 4.0);
        auto rot = [&](double x, double y) -> Point2D {
            return { x * c - y * s, x * s + y * c };
        };
        std::vector<Point2D> diag = { rot(0, 0), rot(10, 0), rot(10, 1.0), rot(0, 1.0) };
        double w = ComputePolygonClearWidthM(diag);
        assert(Approx(w, 1.0));
    }

    // 3. L-shaped corridor (Finding 3): 1.0m wide arms inside a 6.0m x 6.0m bounding box
    // Old bounding-box code returned 6.0m; new function returns 1.0m (FAILs against >= 2.0m).
    {
        std::vector<Point2D> lShape = {
            {0, 0}, {6, 0}, {6, 1}, {1, 1}, {1, 6}, {0, 6}
        };
        double w = ComputePolygonClearWidthM(lShape);
        assert(Approx(w, 1.0));
    }

    // 4. Duplicate & collinear vertices + closing duplicate vertex
    {
        std::vector<Point2D> dup = {
            {0, 0}, {3, 0}, {6, 0}, {6, 0}, {6, 1.4}, {0, 1.4}, {0, 0}
        };
        double w = ComputePolygonClearWidthM(dup);
        assert(Approx(w, 1.4));
    }

    // 5. Sliver < 0.5m returns 0.35m (filtered by BimExtractor's corrW >= 0.5 guard)
    {
        std::vector<Point2D> sliver = { {0, 0}, {4, 0}, {4, 0.35}, {0, 0.35} };
        double w = ComputePolygonClearWidthM(sliver);
        assert(Approx(w, 0.35));
    }

    // 6. Corridor with inner hole (shaft/column): 4.0m wide corridor with hole leaving 0.9m clear -> 0.9m
    {
        std::vector<Point2D> outer = { {0, 0}, {10, 0}, {10, 4}, {0, 4} };
        std::vector<std::vector<Point2D>> holes = {
            { {3, 0.9}, {5, 0.9}, {5, 2.5}, {3, 2.5} }
        };
        double w = ComputePolygonClearWidthM(outer, holes);
        assert(Approx(w, 0.9));
    }

    // 7. Corridor with hole crossing outer boundary (shaft drawn partly outside y=-0.5..2.5)
    // Walkable clear width between y=2.5 and y=4.0 is 1.5m; must not return 0 or negative.
    {
        std::vector<Point2D> outer = { {0, 0}, {10, 0}, {10, 4}, {0, 4} };
        std::vector<std::vector<Point2D>> holes = {
            { {3, -0.5}, {5, -0.5}, {5, 2.5}, {3, 2.5} }
        };
        double w = ComputePolygonClearWidthM(outer, holes);
        assert(Approx(w, 1.5));
    }

    // 8. Building block length (Finding 17 heuristic): two 120m blocks separated by 30m -> 120m (not 270m)
    {
        std::vector<BimGeometry::Box2D> blocks = {
            {0, 0, 120, 0.3}, {120, 0, 120.3, 20},
            {150.3, 0, 270.3, 0.3}, {270.0, 0, 270.3, 20}
        };
        double len = BimGeometry::ComputeMaxBlockLengthM(blocks);
        assert(Approx(len, 120.0, 0.5));
    }

    // 9. Compartment Polygon Area: 45-degree rotated 30m x 30m square -> 900.0 sqm (not 1800.0 sqm)
    {
        const double c = std::cos(3.14159265358979323846 / 4.0);
        const double s = std::sin(3.14159265358979323846 / 4.0);
        auto rot = [&](double x, double y) -> Point2D {
            return { x * c - y * s, x * s + y * c };
        };
        std::vector<Point2D> sq = { rot(0, 0), rot(30, 0), rot(30, 30), rot(0, 30) };
        double area = BimGeometry::ComputePolygonAreaSqm(sq);
        assert(Approx(area, 900.0, 1e-3));

        // Subtract inner void 2m x 2m -> 896.0 sqm
        std::vector<std::vector<Point2D>> holes = { { rot(5, 5), rot(7, 5), rot(7, 7), rot(5, 7) } };
        double areaWithHole = BimGeometry::ComputePolygonAreaSqm(sq, holes);
        assert(Approx(areaWithHole, 896.0, 1e-3));
    }

    // 10. Staircase Grouping: 2-storey single stair (STAIR - 005 on GF + 1F) counts as 1, not 2
    {
        std::vector<BimGeometry::StairElementInfo> stairs = {
            { "g1", "STAIR - 005", 0, "GROUND FLOOR", { 10.0, 10.0, 13.0, 15.0 }, 1.25, 0.15, 0.30, "", true },
            { "g2", "STAIR - 005", 1, "FIRST FLOOR",  { 10.0, 10.0, 13.0, 15.0 }, 1.25, 0.15, 0.30, "", true },
            { "g3", "STAIR - SVC", 0, "GROUND FLOOR", { 30.0, 10.0, 32.0, 14.0 }, 0.90, 0.17, 0.25, "", false }
        };
        auto groups = BimGeometry::GroupStaircasesByFootprint(stairs);
        assert(groups.size() == 2);
        assert(BimGeometry::CountEscapeStaircases(groups) == 1);
    }

    // 11. Per-Room Unilateral Daylight Ratio:
    // Room A (5x4m, window head 2.2m) + Room B (3x3m, low window head 1.425m) -> 3.0 / 1.425 = 2.105 (not 4.0 / 1.425 = 2.807)
    // Plus Room C with windows on 2 perpendicular walls -> skipped (not unilateral)
    {
        std::vector<BimGeometry::RoomZone2D> rooms = {
            { "rA", "Bedroom A", 0, { {0, 0}, {5, 0}, {5, 4}, {0, 4} } },
            { "rB", "Kitchen B", 0, { {10, 0}, {13, 0}, {13, 3}, {10, 3} } },
            { "rC", "Corner Living", 0, { {20, 0}, {28, 0}, {28, 8}, {20, 8} } }
        };
        std::vector<BimGeometry::WindowOpening2D> windows = {
            { "wA", "W2", 0, {2.5, 0.0}, 2.20 },
            { "wB", "W1", 0, {11.5, 0.0}, 1.425 },
            { "wC1", "W3", 0, {24.0, 0.0}, 2.20 },
            { "wC2", "W4", 0, {28.0, 4.0}, 2.20 }
        };
        auto dl = BimGeometry::ComputeUnilateralDaylightRatio(rooms, windows);
        assert(dl.found);
        assert(dl.worstRoomGuid == "rB");
        assert(Approx(dl.maxRatio, 3.0 / 1.425, 1e-3));
    }

    std::cout << "corridor_geom_tests: 11 passed, 0 failed\n";
    return 0;
}
