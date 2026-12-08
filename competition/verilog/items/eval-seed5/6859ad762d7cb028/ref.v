module stage_64a07f (
    input clk,
    input reset,
    input din,
    output reg found
);
  reg [4:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd5) && ({h, din} == 6'b110010);
  always @(posedge clk) begin
    if (reset) begin h <= 5'd0; cnt <= 3'd0; found <= 1'b0; end
    else begin
      found <= m;
      if (m) begin h <= 5'd0; cnt <= 3'd0; end
      else begin
        h <= {h[3:0], din};
        if (cnt != 3'd5) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
