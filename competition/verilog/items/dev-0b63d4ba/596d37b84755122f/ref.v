module path_03d429 (
    input clk,
    input reset,
    input raw,
    output reg clean
);
  reg [1:0] cnt;
  always @(posedge clk) begin
    if (reset) begin clean <= 1'b0; cnt <= 2'd0; end
    else begin
      if (raw == clean) begin cnt <= 2'd0; end
      else if (cnt == 2'd1) begin clean <= raw; cnt <= 2'd0; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
