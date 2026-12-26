namespace WarElephants
{
    /// <summary>
    /// Generated with the clips of the stabbing (for_review/stab_in_game_2026-12-25/stage10.py): when things
    /// happen in them, and where the rider and the howdah crew fly when the elephant crashes. Frames at 24 a
    /// second. The clips hold all of their height; the way along the ground is done by moving the agents.
    /// Metres from the elephant's own place at that moment, to its right and ahead of it.
    /// </summary>
    internal static class ElephantCrashPath
    {
        public const int StabLastFrame = 42;
        public const int CrashLastFrame = 169;
        public const int DeadFrame = 125;            // the crash clip hands over to the dead one here

        // the rider, the first crewman, the second
        public static readonly int[] ThrowFrame = { 80, 83, 86 };      // of the crash clip
        public static readonly int[] LandFrame = { 45, 43, 38 };
        public static readonly int[] LastFrame = { 69, 67, 62 };

        /// <summary>How fast the elephant still slid in the clip when they were thrown, m/s: part of their way.</summary>
        public static readonly float[] ElephantSpeed = { 4.47f, 4.15f, 3.83f };

        public static readonly float[][] Right =
        {
            new[]                       // the rider
            {
                -0.103f, -0.082f, -0.061f, -0.040f, -0.019f, 0.001f, 0.022f, 0.043f, 0.064f, 0.085f, 0.106f, 0.126f,
                0.147f, 0.168f, 0.189f, 0.210f, 0.231f, 0.251f, 0.272f, 0.293f, 0.314f, 0.335f, 0.356f, 0.376f,
                0.397f, 0.418f, 0.439f, 0.460f, 0.481f, 0.501f, 0.515f, 0.527f, 0.537f, 0.546f, 0.554f, 0.561f,
                0.568f, 0.573f, 0.579f, 0.583f, 0.588f, 0.591f, 0.595f, 0.598f, 0.601f, 0.603f, 0.605f, 0.607f,
                0.609f, 0.611f, 0.612f, 0.613f, 0.614f, 0.616f, 0.616f, 0.617f, 0.618f, 0.619f, 0.619f, 0.620f,
                0.620f, 0.621f, 0.621f, 0.621f, 0.622f, 0.622f, 0.622f, 0.623f, 0.623f, 0.623f,
            },
            new[]                       // the first crewman
            {
                -0.466f, -0.545f, -0.624f, -0.703f, -0.782f, -0.861f, -0.941f, -1.020f, -1.099f, -1.178f, -1.257f, -1.336f,
                -1.416f, -1.495f, -1.574f, -1.653f, -1.732f, -1.811f, -1.891f, -1.970f, -2.049f, -2.128f, -2.207f, -2.286f,
                -2.366f, -2.445f, -2.524f, -2.603f, -2.682f, -2.761f, -2.841f, -2.911f, -2.956f, -2.997f, -3.033f, -3.066f,
                -3.095f, -3.121f, -3.145f, -3.166f, -3.185f, -3.202f, -3.217f, -3.231f, -3.243f, -3.254f, -3.264f, -3.273f,
                -3.281f, -3.288f, -3.295f, -3.301f, -3.306f, -3.310f, -3.315f, -3.318f, -3.322f, -3.325f, -3.327f, -3.330f,
                -3.332f, -3.334f, -3.336f, -3.337f, -3.339f, -3.340f, -3.341f, -3.342f,
            },
            new[]                       // the second
            {
                0.028f, -0.085f, -0.197f, -0.310f, -0.422f, -0.535f, -0.647f, -0.760f, -0.872f, -0.985f, -1.097f, -1.210f,
                -1.322f, -1.435f, -1.547f, -1.660f, -1.772f, -1.885f, -1.997f, -2.110f, -2.222f, -2.335f, -2.447f, -2.560f,
                -2.672f, -2.785f, -2.897f, -3.010f, -3.122f, -3.235f, -3.347f, -3.427f, -3.489f, -3.543f, -3.593f, -3.637f,
                -3.677f, -3.712f, -3.744f, -3.773f, -3.799f, -3.822f, -3.842f, -3.861f, -3.878f, -3.893f, -3.906f, -3.918f,
                -3.929f, -3.939f, -3.947f, -3.955f, -3.962f, -3.968f, -3.974f, -3.979f, -3.984f, -3.988f, -3.991f, -3.995f,
                -3.998f, -4.000f, -4.003f,
            },
        };

        public static readonly float[][] Front =
        {
            new[]                       // the rider
            {
                1.246f, 1.546f, 1.846f, 2.146f, 2.446f, 2.746f, 3.046f, 3.346f, 3.646f, 3.946f, 4.246f, 4.546f,
                4.846f, 5.146f, 5.446f, 5.746f, 6.046f, 6.346f, 6.646f, 6.946f, 7.246f, 7.546f, 7.846f, 8.146f,
                8.446f, 8.746f, 9.046f, 9.346f, 9.646f, 9.946f, 10.147f, 10.308f, 10.453f, 10.583f, 10.700f, 10.804f,
                10.898f, 10.983f, 11.058f, 11.126f, 11.187f, 11.242f, 11.291f, 11.335f, 11.374f, 11.409f, 11.441f, 11.470f,
                11.495f, 11.518f, 11.539f, 11.557f, 11.574f, 11.589f, 11.602f, 11.614f, 11.625f, 11.635f, 11.643f, 11.651f,
                11.658f, 11.664f, 11.670f, 11.675f, 11.679f, 11.684f, 11.687f, 11.690f, 11.693f, 11.696f,
            },
            new[]                       // the first crewman
            {
                0.628f, 0.878f, 1.128f, 1.378f, 1.628f, 1.878f, 2.128f, 2.378f, 2.628f, 2.878f, 3.128f, 3.378f,
                3.628f, 3.878f, 4.128f, 4.378f, 4.628f, 4.878f, 5.128f, 5.378f, 5.628f, 5.878f, 6.128f, 6.378f,
                6.628f, 6.878f, 7.128f, 7.378f, 7.628f, 7.878f, 8.128f, 8.351f, 8.494f, 8.622f, 8.736f, 8.839f,
                8.932f, 9.015f, 9.089f, 9.156f, 9.216f, 9.270f, 9.318f, 9.361f, 9.400f, 9.435f, 9.466f, 9.494f,
                9.519f, 9.542f, 9.562f, 9.581f, 9.597f, 9.612f, 9.625f, 9.637f, 9.647f, 9.657f, 9.665f, 9.673f,
                9.680f, 9.686f, 9.691f, 9.696f, 9.701f, 9.705f, 9.708f, 9.712f,
            },
            new[]                       // the second
            {
                0.238f, 0.422f, 0.605f, 0.788f, 0.972f, 1.155f, 1.338f, 1.522f, 1.705f, 1.888f, 2.072f, 2.255f,
                2.438f, 2.622f, 2.805f, 2.988f, 3.172f, 3.355f, 3.538f, 3.722f, 3.905f, 4.088f, 4.272f, 4.455f,
                4.638f, 4.822f, 5.005f, 5.188f, 5.372f, 5.555f, 5.738f, 5.869f, 5.969f, 6.058f, 6.139f, 6.211f,
                6.276f, 6.334f, 6.386f, 6.432f, 6.474f, 6.512f, 6.546f, 6.576f, 6.603f, 6.628f, 6.649f, 6.669f,
                6.687f, 6.703f, 6.717f, 6.729f, 6.741f, 6.751f, 6.760f, 6.769f, 6.776f, 6.783f, 6.789f, 6.794f,
                6.799f, 6.803f, 6.807f,
            },
        };
    }
}
