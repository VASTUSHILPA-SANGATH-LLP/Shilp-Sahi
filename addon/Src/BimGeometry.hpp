#pragma once

#include <string>
#include <vector>

namespace BimGeometry {

struct Point2D {
    double x = 0.0;
    double y = 0.0;
};

struct Box2D {
    double xMin = 0.0;
    double yMin = 0.0;
    double xMax = 0.0;
    double yMax = 0.0;
};

struct StairElementInfo {
    std::string guid;
    std::string eid;
    short floorInd = 0;
    std::string storyName;
    Box2D bbox;
    double flightWidth = 0.0;
    double riserHeight = 0.0;
    double treadDepth = 0.0;
    std::string explicitStaircaseId;
    bool isEscape = true;
};

struct StaircaseGroup {
    std::string staircaseId;
    std::vector<StairElementInfo> elements;
    double minFlightWidth = 0.0;
    bool isEscape = true;
};

struct WindowOpening2D {
    std::string guid;
    std::string eid;
    short floorInd = 0;
    Point2D center;
    double headHeightM = 0.0;
};

struct RoomZone2D {
    std::string guid;
    std::string name;
    short floorInd = 0;
    std::vector<Point2D> polygon;
};

struct DaylightResult {
    bool found = false;
    double maxRatio = 0.0;
    double worstDepthM = 0.0;
    double worstHeadM = 0.0;
    std::string worstRoomGuid;
    std::string worstRoomName;
    std::string worstWindowGuid;
};

// Computes minimum clear width (in meters) across a simple 2D polygon (with optional inner holes)
// by casting inward edge-normal rays from the outer boundary and outward rays from each hole.
double ComputePolygonClearWidthM(
    const std::vector<Point2D>& polygon,
    const std::vector<std::vector<Point2D>>& holes = {});

// Computes 2D polygon area in square meters (outer contour minus inner holes).
double ComputePolygonAreaSqm(
    const std::vector<Point2D>& polygon,
    const std::vector<std::vector<Point2D>>& holes = {});

// Clusters structural wall boxes into connected building blocks.
// Note: jointTolM = 0.25 m (0.50 m split gap) is a modeling heuristic; clause 10.11.3.1
// does not specify a numeric expansion-joint gap width.
double ComputeMaxBlockLengthM(const std::vector<Box2D>& wallBoxes, double jointTolM = 0.25);

// Clusters multi-storey stair elements with overlapping XY footprints (or shared explicitStaircaseId)
// into logical staircases so one continuous shaft counts as 1 staircase, not N.
std::vector<StaircaseGroup> GroupStaircasesByFootprint(
    const std::vector<StairElementInfo>& stairs,
    double xyTolM = 0.25);

int CountEscapeStaircases(const std::vector<StaircaseGroup>& groups);

// Computes worst-case unilateral daylighting depth-to-window-head ratio per room.
// Skips rooms with openings on 2+ distinct wall orientations.
DaylightResult ComputeUnilateralDaylightRatio(
    const std::vector<RoomZone2D>& rooms,
    const std::vector<WindowOpening2D>& windows,
    double wallSnapTolM = 0.65);

} // namespace BimGeometry
