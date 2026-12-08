module sat_counter4 (
  input clk,
  input rst,
  input en,
  input up,
  output reg [3:0] count,
  output at_max,
  output at_min
);
  assign at_max = (count == 4'd15);
  assign at_min = (count == 4'd0);
  always @(posedge clk) begin
    if (rst) count <= 4'd0;
    else if (en) begin
      if (up && count != 4'd15) count <= count + 4'd1;
      else if (!up && count != 4'd0) count <= count - 4'd1;
    end
  end
endmodule
