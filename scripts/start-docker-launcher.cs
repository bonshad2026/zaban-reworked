using System;
using System.Diagnostics;
using System.IO;

internal static class StartDockerLauncher
{
    private static int Main()
    {
        try
        {
            string projectDirectory = AppDomain.CurrentDomain.BaseDirectory;
            if (!File.Exists(Path.Combine(projectDirectory, "compose.yaml")))
                throw new FileNotFoundException("compose.yaml was not found next to this executable.");

            ProcessStartInfo startInfo = new ProcessStartInfo("docker.exe");
            startInfo.Arguments = "compose up -d --build --force-recreate";
            startInfo.WorkingDirectory = projectDirectory;
            startInfo.UseShellExecute = false;
            using (Process process = Process.Start(startInfo))
            {
                process.WaitForExit();
                if (process.ExitCode != 0)
                    throw new InvalidOperationException("Docker startup failed. Check the messages above.");
            }

            Process.Start(new ProcessStartInfo("http://localhost:8031") { UseShellExecute = true });
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error.Message);
            Console.Error.WriteLine("Press Enter to close this window.");
            Console.ReadLine();
            return 1;
        }
    }
}
