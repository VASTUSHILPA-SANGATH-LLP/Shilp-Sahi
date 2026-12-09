#include "BimGeometry.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace BimGeometry {

namespace {

double SignedArea2(const std::vector<Point2D>& poly)
{
    double sum = 0.0;
    const size_t n = poly.size();
    for (size_t i = 0; i < n; ++i) {
        const Point2D& a = poly[i];
        const Point2D& b = poly[(i + 1) % n];
        sum += (a.x * b.y - b.x * a.y);
    }
    return sum;
}

// Ray origin O + t*D (t > 0) vs segment A + u*(B-A) (u in [0, 1]).
// Returns true and sets tOut if hit with t > eps.
bool RaySegmentIntersect(
    const Point2D& o,
    const Point2D& d,
    const Point2D& a,
    const Point2D& b,
    double& tOut)
{
    const double sx = b.x - a.x;
    const double sy = b.y - a.y;
    const double denom = d.x * sy - d.y * sx;
    if (std::abs(denom) < 1e-12) {
        return false;
    }
    const double qx = a.x - o.x;
    const double qy = a.y - o.y;
    const double t = (qx * sy - qy * sx) / denom;
    const double u = (qx * d.y - qy * d.x) / denom;
    if (t > 1e-5 && u >= -1e-6 && u <= 1.0 + 1e-6) {
        tOut = t;
        return true;
    }
    return false;
}

std::vector<Point2D> CleanRing(const std::vector<Point2D>& ring)
{
    std::vector<Point2D> out;
    out.reserve(ring.size());
    for (const auto& pt : ring) {
        if (out.empty()) {
            out.push_back(pt);
        } else {
            const double dx = pt.x - out.back().x;
            const double dy = pt.y - out.back().y;
            if (dx * dx + dy * dy >= 1e-12) {
                out.push_back(pt);
            }
        }
    }
    while (out.size() >= 2) {
        const double dx = out.back().x - out.front().x;
        const double dy = out.back().y - out.front().y;
        if (dx * dx + dy * dy < 1e-12) {
            out.pop_back();
        } else {
            break;
        }
    }
    return out;
}

} // namespace

double ComputePolygonClearWidthM(
    const std::vector<Point2D>& polygon,
    const std::vector<std::vector<Point2D>>& holes)
{
    std::vector<Point2D> poly = CleanRing(polygon);
    if (poly.size() < 3) {
        return 0.0;
    }

    const double area2 = SignedArea2(poly);
    if (std::abs(area2) < 1e-9) {
        return 0.0;
    }

    struct RingInfo {
        std::vector<Point2D> pts;
        double normalSign; // points into the walkable interior
    };
    std::vector<RingInfo> rings;
    // Outer ring: inward normal points into interior (CCW -> +1, CW -> -1)
    rings.push_back({ std::move(poly), area2 > 0.0 ? 1.0 : -1.0 });

    for (const auto& h : holes) {
        std::vector<Point2D> hr = CleanRing(h);
        if (hr.size() < 3) continue;
        const double hArea2 = SignedArea2(hr);
        if (std::abs(hArea2) < 1e-9) continue;
        // Hole ring: walkable corridor is OUTSIDE the hole, so opposite sign to interior normal
        rings.push_back({ std::move(hr), hArea2 > 0.0 ? -1.0 : 1.0 });
    }

    double minWidth = std::numeric_limits<double>::infinity();
    constexpr double kSamples[3] = { 0.25, 0.50, 0.75 };

    for (size_t rIdx = 0; rIdx < rings.size(); ++rIdx) {
        const auto& pts = rings[rIdx].pts;
        const size_t n = pts.size();
        const double sign = rings[rIdx].normalSign;

        for (size_t i = 0; i < n; ++i) {
            const Point2D& a = pts[i];
            const Point2D& b = pts[(i + 1) % n];
            const double ex = b.x - a.x;
            const double ey = b.y - a.y;
            const double len = std::hypot(ex, ey);
            if (len < 0.30) {
                continue;
            }
            const Point2D dir{ sign * (-ey / len), sign * (ex / len) };

            for (double s : kSamples) {
                const Point2D origin{ a.x + ex * s, a.y + ey * s };
                double bestT = std::numeric_limits<double>::infinity();
                for (size_t tr = 0; tr < rings.size(); ++tr) {
                    const auto& tPts = rings[tr].pts;
                    const size_t tn = tPts.size();
                    for (size_t j = 0; j < tn; ++j) {
                        if (tr == rIdx && j == i) continue;
                        double t = 0.0;
                        if (RaySegmentIntersect(origin, dir, tPts[j], tPts[(j + 1) % tn], t)) {
                            if (t < bestT) {
                                bestT = t;
                            }
                        }
                    }
                }
                if (std::isfinite(bestT) && bestT > 0.05) {
                    minWidth = std::min(minWidth, bestT);
                }
            }
        }
    }

    return std::isfinite(minWidth) ? minWidth : 0.0;
}

double ComputeMaxBlockLengthM(const std::vector<Box2D>& wallBoxes, double jointTolM)
{
    const size_t n = wallBoxes.size();
    if (n == 0) {
        return 0.0;
    }
    std::vector<bool> visited(n, false);
    double maxSpan = 0.0;

    auto overlaps = [&](const Box2D& a, const Box2D& b) -> bool {
        return (a.xMin - jointTolM <= b.xMax + jointTolM) &&
               (a.xMax + jointTolM >= b.xMin - jointTolM) &&
               (a.yMin - jointTolM <= b.yMax + jointTolM) &&
               (a.yMax + jointTolM >= b.yMin - jointTolM);
    };

    std::vector<size_t> queue;
    for (size_t i = 0; i < n; ++i) {
        if (visited[i]) continue;
        visited[i] = true;
        queue.clear();
        queue.push_back(i);
        double minX = wallBoxes[i].xMin;
        double maxX = wallBoxes[i].xMax;
        double minY = wallBoxes[i].yMin;
        double maxY = wallBoxes[i].yMax;

        for (size_t head = 0; head < queue.size(); ++head) {
            const Box2D& cur = wallBoxes[queue[head]];
            for (size_t j = 0; j < n; ++j) {
                if (!visited[j] && overlaps(cur, wallBoxes[j])) {
                    visited[j] = true;
                    queue.push_back(j);
                    minX = std::min(minX, wallBoxes[j].xMin);
                    maxX = std::max(maxX, wallBoxes[j].xMax);
                    minY = std::min(minY, wallBoxes[j].yMin);
                    maxY = std::max(maxY, wallBoxes[j].yMax);
                }
            }
        }
        maxSpan = std::max(maxSpan, std::max(maxX - minX, maxY - minY));
    }
    return maxSpan;
}

double ComputePolygonAreaSqm(
    const std::vector<Point2D>& polygon,
    const std::vector<std::vector<Point2D>>& holes)
{
    std::vector<Point2D> outer = CleanRing(polygon);
    if (outer.size() < 3) {
        return 0.0;
    }
    double area = 0.5 * std::abs(SignedArea2(outer));
    for (const auto& h : holes) {
        std::vector<Point2D> hr = CleanRing(h);
        if (hr.size() >= 3) {
            area -= 0.5 * std::abs(SignedArea2(hr));
        }
    }
    return area > 0.0 ? area : 0.0;
}

std::vector<StaircaseGroup> GroupStaircasesByFootprint(
    const std::vector<StairElementInfo>& stairs,
    double xyTolM)
{
    const size_t n = stairs.size();
    std::vector<bool> visited(n, false);
    std::vector<StaircaseGroup> groups;

    auto connected = [&](const StairElementInfo& a, const StairElementInfo& b) -> bool {
        if (!a.explicitStaircaseId.empty() && !b.explicitStaircaseId.empty()) {
            return a.explicitStaircaseId == b.explicitStaircaseId;
        }
        return (a.bbox.xMin - xyTolM <= b.bbox.xMax + xyTolM) &&
               (a.bbox.xMax + xyTolM >= b.bbox.xMin - xyTolM) &&
               (a.bbox.yMin - xyTolM <= b.bbox.yMax + xyTolM) &&
               (a.bbox.yMax + xyTolM >= b.bbox.yMin - xyTolM);
    };

    std::vector<size_t> queue;
    int groupIdx = 1;
    for (size_t i = 0; i < n; ++i) {
        if (visited[i]) continue;
        visited[i] = true;
        queue.clear();
        queue.push_back(i);

        StaircaseGroup grp;
        grp.minFlightWidth = std::numeric_limits<double>::infinity();
        grp.isEscape = true;

        for (size_t head = 0; head < queue.size(); ++head) {
            const size_t curIdx = queue[head];
            const auto& cur = stairs[curIdx];
            grp.elements.push_back(cur);
            if (!cur.isEscape) {
                grp.isEscape = false;
            }
            if (cur.flightWidth > 0.3 && cur.flightWidth < grp.minFlightWidth) {
                grp.minFlightWidth = cur.flightWidth;
            }
            if (grp.staircaseId.empty() && !cur.explicitStaircaseId.empty()) {
                grp.staircaseId = cur.explicitStaircaseId;
            }
            for (size_t j = 0; j < n; ++j) {
                if (!visited[j] && connected(cur, stairs[j])) {
                    visited[j] = true;
                    queue.push_back(j);
                }
            }
        }
        if (grp.staircaseId.empty()) {
            grp.staircaseId = "STAIR-GRP-" + std::to_string(groupIdx);
        }
        if (!std::isfinite(grp.minFlightWidth)) {
            grp.minFlightWidth = 0.0;
        }
        groups.push_back(std::move(grp));
        ++groupIdx;
    }
    return groups;
}

int CountEscapeStaircases(const std::vector<StaircaseGroup>& groups)
{
    int count = 0;
    for (const auto& g : groups) {
        if (g.isEscape) ++count;
    }
    return count;
}

namespace {

double PointToSegmentDist(const Point2D& p, const Point2D& a, const Point2D& b)
{
    const double dx = b.x - a.x;
    const double dy = b.y - a.y;
    const double len2 = dx * dx + dy * dy;
    if (len2 < 1e-12) {
        return std::hypot(p.x - a.x, p.y - a.y);
    }
    double t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / len2;
    if (t < 0.0) t = 0.0;
    if (t > 1.0) t = 1.0;
    const double px = a.x + t * dx;
    const double py = a.y + t * dy;
    return std::hypot(p.x - px, p.y - py);
}

} // namespace

DaylightResult ComputeUnilateralDaylightRatio(
    const std::vector<RoomZone2D>& rooms,
    const std::vector<WindowOpening2D>& windows,
    double wallSnapTolM)
{
    DaylightResult res;
    for (const auto& room : rooms) {
        std::vector<Point2D> poly = CleanRing(room.polygon);
        if (poly.size() < 3) continue;
        const double area2 = SignedArea2(poly);
        if (std::abs(area2) < 1e-6) continue;
        const double normalSign = area2 > 0.0 ? 1.0 : -1.0;

        struct MatchedWin {
            size_t edgeIdx;
            Point2D inwardNormal;
            Point2D edgeA;
            double headHeightM;
            std::string guid;
        };
        std::vector<MatchedWin> matched;
        const size_t n = poly.size();

        for (const auto& win : windows) {
            if (win.floorInd != room.floorInd || win.headHeightM <= 0.3) continue;
            double bestDist = wallSnapTolM + 1.0;
            size_t bestEdge = 0;
            Point2D bestNormal{ 0.0, 0.0 };
            bool foundEdge = false;
            for (size_t i = 0; i < n; ++i) {
                const Point2D& a = poly[i];
                const Point2D& b = poly[(i + 1) % n];
                const double ex = b.x - a.x;
                const double ey = b.y - a.y;
                const double len = std::hypot(ex, ey);
                if (len < 1e-6) continue;
                const double d = PointToSegmentDist(win.center, a, b);
                if (d <= wallSnapTolM && d < bestDist) {
                    bestDist = d;
                    bestEdge = i;
                    bestNormal = { (-ey / len) * normalSign, (ex / len) * normalSign };
                    foundEdge = true;
                }
            }
            if (foundEdge) {
                matched.push_back({ bestEdge, bestNormal, poly[bestEdge], win.headHeightM, win.guid });
            }
        }

        if (matched.empty()) continue;

        // Check if windows sit on 2+ distinct wall orientations (dot < 0.90) -> skip dual-side rooms
        bool multiOrientation = false;
        const Point2D& refN = matched[0].inwardNormal;
        for (size_t i = 1; i < matched.size(); ++i) {
            const double dot = refN.x * matched[i].inwardNormal.x + refN.y * matched[i].inwardNormal.y;
            if (dot < 0.90) {
                multiOrientation = true;
                break;
            }
        }
        if (multiOrientation) continue;

        // Measure perpendicular depth from window wall inward to farthest room vertex
        const Point2D& origin = matched[0].edgeA;
        double maxDepth = 0.0;
        for (const auto& v : poly) {
            const double proj = (v.x - origin.x) * refN.x + (v.y - origin.y) * refN.y;
            if (proj > maxDepth) {
                maxDepth = proj;
            }
        }
        if (maxDepth <= 0.1) continue;

        double minHead = std::numeric_limits<double>::infinity();
        std::string minHeadGuid;
        for (const auto& m : matched) {
            if (m.headHeightM < minHead) {
                minHead = m.headHeightM;
                minHeadGuid = m.guid;
            }
        }
        if (!std::isfinite(minHead) || minHead <= 0.1) continue;

        const double ratio = maxDepth / minHead;
        if (!res.found || ratio > res.maxRatio) {
            res.found = true;
            res.maxRatio = ratio;
            res.worstDepthM = maxDepth;
            res.worstHeadM = minHead;
            res.worstRoomGuid = room.guid;
            res.worstRoomName = room.name;
            res.worstWindowGuid = minHeadGuid;
        }
    }
    return res;
}

} // namespace BimGeometry
