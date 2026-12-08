module stage_3f7f72 (
    input clk,
    input rst,
    input x,
    output reg hit
);
  reg [4:0] h;
  reg [2:0] cnt;
  wire m = (cnt == 3'd5) && ({h, x} == 6'b000111);
  always @(posedge clk) begin
    if (rst) begin h <= 5'd0; cnt <= 3'd0; hit <= 1'b0; end
    else begin
      hit <= m;
      if (m) begin h <= 5'd0; cnt <= 3'd0; end
      else begin
        h <= {h[3:0], x};
        if (cnt != 3'd5) cnt <= cnt + 1'b1;
      end
    end
  end
endmodule
