module stage_800296 (
    input clk,
    input rst,
    input x,
    output reg hit
);
  reg [3:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd4) && ({h, x} == 5'b10010);
  always @(posedge clk) begin
    if (rst) begin h <= 4'd0; cnt <= 3'd0; hit <= 1'b0; end
    else begin
      hit <= m;
      if (m) begin h <= 4'd0; cnt <= 3'd0; end
      else begin
        h <= {h[2:0], x};
        if (cnt != 3'd4) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
